"""Regressions for multi-image generation and the Xiaohongshu preview."""
from pathlib import Path

from PIL import Image
from streamlit.testing.v1 import AppTest

import image_workspace
import zao_image
from mobile_preview import mobile_markup
from publishing import export_images

ROOT = Path(__file__).resolve().parents[1]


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


def test_xiaohongshu_preview_includes_all_post_content_and_other_platforms_keep_their_markup():
    landscape = Image.new('RGB', (64, 36), 'blue')
    xhs = mobile_markup('xiaohongshu', '乌镇', '开头\n最后一段', '#水乡', [landscape, landscape], cn=True)
    assert 'PAELEAP 旅行手记' in xhs
    assert 'delivery-phone-content' not in xhs
    assert '开头<br>最后一段' in xhs
    assert '#水乡' in xhs
    assert '左右滑动查看图片' in xhs
    assert xhs.index('delivery-phone-slides') < xhs.index('delivery-xhs-copy') < xhs.index('<footer')
    for platform in ('douyin', 'weibo'):
        markup = mobile_markup(platform, 'Title', 'Text', '#tags', [landscape])
        assert 'delivery-phone-content' in markup
        assert 'delivery-xhs-' not in markup
