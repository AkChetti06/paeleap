from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from streamlit.testing.v1 import AppTest

from publishing import export_images, make_post_package, post_content


ROOT = Path(__file__).resolve().parents[1]


def test_wuzhen_demo_exports_the_selected_platform_with_the_three_photo_album():
    app = AppTest.from_file(str(ROOT / 'app.py'))
    app.query_params['demo'] = 'wuzhen'
    app.run()
    app.button(key='enter_studio').click().run()
    assert app.radio(key='platform').value is None
    assert app.selectbox(key='input_category').value is None
    assert app.selectbox(key='example').value is None
    assert app.selectbox(key='target_audience').value is None
    assert app.button(key='generate_caption').disabled

    app.radio(key='platform').set_value('xiaohongshu').run()
    app.selectbox(key='input_category').select('古镇／历史街区').run()
    app.selectbox(key='example').select('乌镇西栅').run()
    assert app.multiselect(key='focus_choices').value == []
    app.multiselect(key='focus_choices').set_value(['水乡风景', '蓝印花布']).run()
    # The blank-start demo requires tone and purpose as well as audience.
    app.selectbox(key='text_style').select('简洁').run()
    app.selectbox(key='copy_purpose').select('种草推荐').run()

    for audience, caption_fragment in [
        ('一般游客', '慢慢走'),
        ('亲子家庭', '找一找'),
        ('学生／研学团体', '观察笔记'),
    ]:
        app.selectbox(key='target_audience').select(audience).run()
        app.button(key='generate_caption').click().run()
        caption = app.text_area(key='draft_0_caption').value
        assert caption_fragment in caption
        assert '老邮局' not in caption

    app.radio(key='workspace').set_value('image').run()
    assert [photo['asset'] for photo in app.session_state['result']['photos']] == [
        'wuzhen-canal.jpg', 'wuzhen-dyehouse.jpg', 'wuzhen-blue-hour.jpg']
    assert app.session_state['result']['image_plan']['asset'] == 'wuzhen-canal.jpg'
    app.button(key='workflow_next').click().run()
    state = app.session_state
    caption = post_content(state['result'], state)

    for platform, expected_size in [
        ('xiaohongshu', (1080, 1440)), ('douyin', (1080, 1440)), ('weibo', (1080, 1080))
    ]:
        app.radio(key='delivery_platform').set_value(platform).run()
        assert not app.exception
        assert state['result']['text_plan']['platform'] == 'xiaohongshu'
        assert post_content(state['result'], state) == caption
        images = export_images(state['result'], platform=platform)
        assert [image.size for image in images] == [expected_size] * 3
        with ZipFile(BytesIO(make_post_package(caption, images, platform, concept=True))) as archive:
            assert archive.namelist() == [
                'caption.txt', 'images/01.png', 'images/02.png', 'images/03.png', 'README.txt']
            assert archive.read('caption.txt').decode() == caption
            assert 'concept imagery' in archive.read('README.txt').decode()
