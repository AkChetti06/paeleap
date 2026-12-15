"""Regressions for multi-image generation and the mobile post previews."""
from pathlib import Path

from PIL import Image
from streamlit.testing.v1 import AppTest

import image_workspace
import zao_image
from delivery_components import preview_url
from mobile_preview import mobile_markup
from publishing import export_images

ROOT = Path(__file__).resolve().parents[1]


def test_wuzhen_sample_album_opens_automatically_and_stays_empty_after_clearing():
    app = AppTest.from_file(str(ROOT / 'app.py')).run()
    app.button(key='enter_studio').click().run()
    app.button(key='generate_caption').click().run()
    assert not app.session_state['result'].get('photos')
    app.button(key='caption_to_image').click().run()
    result = app.session_state['result']
    assert [photo['asset'] for photo in result['photos']] == [
        'wuzhen-canal.jpg', 'wuzhen-dyehouse.jpg', 'wuzhen-blue-hour.jpg']
    assert result['image_plan']['asset'] == 'wuzhen-canal.jpg'
    assert all(button.key != 'delivery_example_photos' for button in app.button)

    app.button(key='remove_photo').click().run()
    app.button(key='workflow_back').click().run()
    app.button(key='caption_to_image').click().run()
    assert not app.session_state['result'].get('photos')
    assert app.session_state['result'].get('image') is None

    app.button(key='workflow_back').click().run()
    app.selectbox(key='input_category').select('自然景观').run()
    app.button(key='generate_caption').click().run()
    app.button(key='caption_to_image').click().run()
    assert app.session_state['result']['text_plan']['attraction'] == '杭州西湖'
    assert not app.session_state['result'].get('photos')
    assert not app.exception


def test_generation_appends_pages_and_cover_reorder_delete_update_export(monkeypatch):
    responses = iter(['green', 'blue', None, 'yellow'])

    def generate_image(prompt, ratio):
        color = next(responses)
        if color is None:
            raise zao_image.ZaoImageError('Test provider failure')
        return Image.new('RGB', (60, 80), color)

    monkeypatch.setattr(zao_image, 'enabled', lambda: True)
    monkeypatch.setattr(zao_image, 'generate_image', generate_image)
    app = AppTest.from_file(str(ROOT / 'app.py')).run()
    app.button(key='enter_studio').click().run()
    app.button(key='generate_caption').click().run()
    result = app.session_state['result']
    red_image = Image.new('RGB', (60, 80), 'red')
    result.update(image=red_image, image_source='ai_generated', image_plan={'provider': 'ZaoAPI'})
    app.radio(key='workspace').set_value('image').run()
    cover_id = app.session_state['result']['photos'][0]['digest']

    app.button(key='generate_image').click().run()
    app.button(key='generate_image').click().run()
    first_three = [photo['digest'] for photo in app.session_state['result']['photos']]
    assert len(first_three) == 3 and first_three[0] == cover_id
    app.button(key='generate_image').click().run()
    assert any('Test provider failure' in error.value for error in app.error)
    assert [photo['digest'] for photo in app.session_state['result']['photos']] == first_three
    app.button(key='generate_image').click().run()
    result = app.session_state['result']
    fourth = result['photos'][-1]['digest']
    assert [photo['digest'] for photo in result['photos']] == [*first_three, fourth]
    assert result['image'] is red_image
    assert result['image_plan']['provider'] == 'ZaoAPI'

    reordered = [fourth, *first_three]
    events = iter([{'order': reordered}, {}])
    monkeypatch.setattr(image_workspace, 'album_control', lambda **kwargs: next(events, {}))
    app.run()
    assert app.session_state['photo_digest'] == fourth
    events = iter([{'delete': fourth}, {}])
    app.run()
    assert app.session_state['photo_digest'] == cover_id
    app.button(key='undo_photo_delete').click().run()
    assert app.session_state['photo_digest'] == fourth
    app.button(key='workflow_next').click().run()
    assert not app.exception
    assert [image.getpixel((3, 3)) for image in export_images(app.session_state['result'])] == [
        (255, 255, 0), (255, 0, 0), (0, 128, 0), (0, 0, 255)]


def test_xiaohongshu_preview_includes_all_post_content():
    landscape = Image.new('RGB', (64, 36), 'blue')
    xhs = mobile_markup('xiaohongshu', '乌镇', '开头\n最后一段', '#水乡', [landscape, landscape], cn=True)
    assert 'PAELEAP 旅行手记' in xhs
    assert 'delivery-phone-content' not in xhs
    assert '开头<br>最后一段' in xhs
    assert '#水乡' in xhs
    assert '左右滑动查看图片' in xhs
    assert xhs.index('delivery-phone-slides') < xhs.index('delivery-xhs-copy') < xhs.index('<footer')


def test_douyin_and_weibo_previews_include_the_full_post_and_preserve_photo_order():
    photos = [Image.new('RGB', (64, 36), color) for color in ('green', 'blue', 'red', 'yellow')]
    content = ('水乡旅行', '第一段\n\n最后一段 <正文>', '#水乡 #旅行', photos)
    douyin = mobile_markup('douyin', *content, cn=True, ai=True)
    weibo = mobile_markup('weibo', *content, cn=True, ai=True)

    for markup in (douyin, weibo):
        assert 'delivery-phone-content' not in markup
        assert markup.count('<figure>') == 4
        positions = [markup.index(preview_url(image, (620, 830))) for image in photos]
        assert positions == sorted(positions)
        assert '水乡旅行' in markup
        assert '第一段<br><br>最后一段 &lt;正文&gt;' in markup
        assert '#水乡 #旅行' in markup
        assert '含概念图' in markup

    assert douyin.index('delivery-phone-slides') < douyin.index('delivery-full-post-copy')
    assert '上一张图片' in douyin and '下一张图片' in douyin and '1 / 4' in douyin
    assert weibo.index('delivery-full-post-copy') < weibo.index('delivery-phone-grid--2') < weibo.index('<footer')
