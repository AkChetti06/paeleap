"""Approximate mobile post layouts, rendered inside the desktop review page."""
from html import escape

from delivery_components import preview_url
from platform_profiles import platform_label


def _text(value):
    return escape(str(value or '')).replace('\r\n', '\n').replace('\r', '\n').replace('\n', '<br>')


def _xiaohongshu_post(phone_name, headline, body, tags, media, credit, *, cn, photo_count):
    """Show the complete note using the earlier preview's author-first format."""
    byline = 'PAELEAP 旅行手记' if cn else 'PAELEAP Travel Notes'
    header = '小红书 · 图文预览' if cn else 'Xiaohongshu · Post preview'
    hint = '左右滑动查看图片' if cn else 'Swipe sideways to view the photos'
    actions_label = '图文互动示意' if cn else 'Post interactions preview'
    actions = ('点赞', '收藏', '评论') if cn else ('Like', 'Save', 'Comment')
    swipe_hint = f'<p class="delivery-xhs-swipe">{hint}</p>' if photo_count > 1 else ''
    action_row = ''.join(
        f'<span class="delivery-xhs-action delivery-xhs-{icon}">{text}</span>'
        for icon, text in zip(('like', 'save', 'comment'), actions))
    return (
        f'<article class="delivery-phone delivery-phone--xiaohongshu" aria-label="{phone_name}">'
        f'<header class="delivery-xhs-header">{header}</header>'
        f'<div class="delivery-xhs-byline"><span aria-hidden="true">P</span>{byline}</div>'
        f'{media}{swipe_hint}<section class="delivery-xhs-copy">{headline}{body}{tags}{credit}</section>'
        f'<footer class="delivery-xhs-actions" aria-label="{actions_label}">{action_row}</footer>'
        '</article>')


def mobile_markup(platform, title, caption, hashtags, images, *, cn=False, ai=False):
    def tr(en, zh):
        return zh if cn else en

    name = platform_label(platform, '中文' if cn else 'English')
    phone_name = tr('Mobile post simulation', '手机图文模拟预览')
    post_type = tr(' · Image post', ' · 图文')
    header = f'<header class="delivery-phone-header">{escape(name + post_type)}</header>'
    headline = f'<h3 class="delivery-phone-title">{_text(title)}</h3>'
    body = f'<div class="delivery-phone-caption">{_text(caption)}</div>'
    tags = f'<p class="delivery-phone-tags">{_text(hashtags)}</p>'

    if not images:
        media = '<div class="delivery-phone-empty">' + tr('No image added', '尚未添加配图') + '</div>'
    else:
        total = len(images)
        slides = []
        for number, image in enumerate(images, 1):
            alt = tr(f'Photo {number} of {total}', f'第 {number} 张照片，共 {total} 张')
            count = f'<span aria-hidden="true">{number}/{total}</span>' if total > 1 and platform != 'weibo' else ''
            src = preview_url(image, (620, 830))
            slides.append(f'<figure><img draggable="false" alt="{alt}" src="{src}">{count}</figure>')

        if platform == 'weibo':
            media = '<div class="delivery-phone-grid">' + ''.join(slides) + '</div>'
        else:
            tab_stop = ' tabindex="0"' if total > 1 else ''
            hint = tr('Photo gallery. Scroll sideways for more.', '图集，可左右滚动。')
            media = f'<div class="delivery-phone-slides"{tab_stop} aria-label="{hint}">' + ''.join(slides) + '</div>'

    credit = '<p class="delivery-phone-credit">' + tr(
        'Includes concept imagery', '含概念图') + '</p>' if images and ai else ''
    if platform == 'xiaohongshu':
        return _xiaohongshu_post(phone_name, headline, body, tags, media, credit, cn=cn, photo_count=len(images))
    if platform == 'weibo':
        layout = headline + body + media + tags
    else:
        layout = media + headline + body + tags
    return (f'<article class="delivery-phone delivery-phone--{platform}" aria-label="{phone_name}">'
            f'{header}<div class="delivery-phone-content" tabindex="0">{layout}{credit}</div></article>')
