"""Post preparation and manual export, with no platform authentication."""
from hashlib import sha256
from html import escape
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image
import streamlit as st

from delivery_components import copy_control
from local_photo import adapt_photo, post_photos
from platform_profiles import DEFAULT_PLATFORM, PLATFORM_PROFILES, platform_label

CREATOR_URLS = {
    'xiaohongshu': 'https://creator.xiaohongshu.com/',
    'douyin': 'https://creator.douyin.com/',
    'weibo': 'https://weibo.com/',
}
WEB_URLS = {
    'xiaohongshu': 'https://www.xiaohongshu.com/explore',
    'douyin': 'https://www.douyin.com/',
    'weibo': 'https://weibo.com/',
}


def post_parts(result, state):
    variants = result.get('variants', [])
    if not variants:
        return None
    index = max(0, min(state.get('form_caption_variant', 0), len(variants) - 1))
    draft = variants[index]
    prefix = f'form_draft_{index}_'
    return tuple(state.get(prefix + key, ' '.join(draft[key]) if key == 'hashtags' else draft[key])
                 for key in ('title', 'caption', 'hashtags'))


def post_content(result, state):
    parts = post_parts(result, state)
    return '\n\n'.join(parts) if parts else None


def export_images(result, *, platform=None):
    active_platform = platform or result.get('text_plan', {}).get('platform', DEFAULT_PLATFORM)
    settings = result.get('image_settings', {})
    ratio = settings['ratio'] if settings.get('platform') == active_platform else (
        PLATFORM_PROFILES[active_platform]['recommendations']['default_ratio'])
    fit = settings.get('fit', 'crop')
    photos = post_photos(result)
    if photos:
        return [adapt_photo(photo['image'], ratio, fit) for photo in photos]
    image = result.get('image')
    return [adapt_photo(image, ratio, fit)] if image is not None else []


def has_concept_images(result):
    sources = ('bundled_ai_concept', 'ai_generated')
    return (result.get('image_source') in sources
            or any(photo.get('source') in sources for photo in post_photos(result)))


def make_post_package(text, images, platform, *, concept=False):
    """Fixed filenames, photo order and images with source metadata stripped."""
    output = BytesIO()
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('caption.txt', text)
        for index, image in enumerate(images, 1):
            data = BytesIO()
            clean = Image.new('RGB', image.size)
            clean.paste(image.convert('RGB'))
            clean.save(data, format='PNG')
            archive.writestr(f'images/{index:02d}.png', data.getvalue())

        if images:
            upload_steps = ('After reviewing the content, sign in to the official platform, upload images in order, '
                            'paste the caption and publish.\n'
                            '核对内容后，在官方平台登录，按顺序上传图片，粘贴文案并发布。')
        else:
            upload_steps = ('Review and copy the caption from caption.txt. Paste it into the official platform; '
                            'add images there if the post format requires them.\n'
                            '核对并复制 caption.txt 中的文案，粘贴到官方平台。若该图文类型需要图片，请在平台添加。')
        if concept:
            upload_steps += ('\nThis package includes concept imagery. Label it where required.\n'
                             '此包包含概念图，请按平台要求标注。')
        archive.writestr('README.txt', 'Manual publishing / 手动发布\n' + CREATOR_URLS[platform]
                         + '\n' + upload_steps + '\n未自动发布。 / No post has been published by Paeleap.')
    return output.getvalue()


def render_publishing(parts, images, platform, label, lang, *, concept=False):
    text = '\n\n'.join(parts)
    name = platform_label(platform, lang)
    rows = [
        (all(part.strip() for part in parts),
         label('Title, caption and tags are ready', '标题、正文和标签已就绪'),
         label('Review the title, caption and tags', '请检查标题、正文和标签')),
        (bool(images),
         label(f'{len(images)} photos · Cover set' if len(images) != 1 else '1 photo · Cover set',
               f'{len(images)} 张照片 · 已设置封面'),
         label('Text-only post' if platform == 'weibo' else 'Add a cover in Media',
               '当前仅含文案' if platform == 'weibo' else '请在配图中添加封面')),
    ]
    for ready, done, pending in rows:
        mark = '<span class="delivery-status-mark" aria-hidden="true">✓</span>' if ready else (
            '<span class="delivery-status-mark pending" aria-hidden="true">–</span>')
        st.html(f'<p class="delivery-status-row">{mark}<span>{escape(done if ready else pending)}</span></p>')

    digest = sha256((platform + '\0' + text).encode('utf-8'))
    for image in images:
        digest.update(str(image.size).encode('ascii'))
        digest.update(image.tobytes())
    with st.container(key='delivery_review_check'):
        st.checkbox(label('I checked the destination details and image usage rights.',
                          '我已核对景点信息和图片使用权'), key='publish_review_' + digest.hexdigest())

    with st.container(key='delivery_export_actions'):
        st.download_button(label('Download post ZIP', '下载图文 ZIP'),
                           lambda: make_post_package(text, images, platform, concept=concept),
                           file_name=f'paeleap_{platform}_post.zip', mime='application/zip',
                           key='publish_bundle', type='primary', on_click='ignore', width='stretch')
        copy_control(data={'text': text, 'label': label('Copy caption', '复制文案'),
                           'copied': label('Caption copied', '文案已复制'),
                           'manual': label('Press Ctrl or Command + C to copy', '按 Ctrl 或 Command + C 复制')},
                     key='delivery_copy')
    link = label(f'Open {name} creator center', f'打开{name}创作中心')
    st.html(f'<a class="delivery-creator-link" href="{CREATOR_URLS[platform]}" target="_blank" '
            f'rel="noopener noreferrer">{escape(link)} <span aria-hidden="true">↗</span></a>')
    st.html('<p class="delivery-publish-note">' + label('Upload and publish on the official platform.',
                                                     '在官方平台上传并发布。') + '</p>')
