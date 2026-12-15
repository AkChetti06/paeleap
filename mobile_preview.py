"""Approximate mobile post layouts, rendered inside the desktop review page."""
from html import escape

from delivery_components import preview_url
from platform_profiles import platform_label


_DOUYIN_PAGER = """
<script>
(() => {
  const gallery = document.querySelector('.delivery-douyin-gallery');
  const slides = gallery?.querySelector('.delivery-phone-slides');
  const pager = gallery?.querySelector('.delivery-douyin-pager');
  if (!slides || !pager || !pager.hidden) return;

  const [previous, next] = pager.querySelectorAll('button');
  const number = pager.querySelector('output');
  const total = slides.children.length;

  function current() {
    const page = Math.round(slides.scrollLeft / (slides.clientWidth || 1));
    return Math.min(total - 1, Math.max(0, page));
  }

  function showPage() {
    const index = current();
    const position = `${index + 1} / ${total}`;
    if (number.textContent !== position) number.textContent = position;
    previous.setAttribute('aria-disabled', String(index === 0));
    next.setAttribute('aria-disabled', String(index === total - 1));
  }

  for (const button of [previous, next]) {
    button.addEventListener('click', () => {
      if (button.getAttribute('aria-disabled') === 'true') return;
      slides.scrollLeft = (current() + Number(button.value)) * slides.clientWidth;
      showPage();
    });
  }
  slides.addEventListener('scroll', showPage, {passive: true});
  pager.hidden = false;
  showPage();
})();
</script>
"""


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
    headline = f'<h3 class="delivery-phone-title">{_text(title)}</h3>'
    body = f'<div class="delivery-phone-caption">{_text(caption)}</div>'
    tags = f'<p class="delivery-phone-tags">{_text(hashtags)}</p>'

    total = len(images)
    if not total:
        media = '<div class="delivery-phone-empty">' + tr('No image added', '尚未添加配图') + '</div>'
    else:
        slides = []
        for number, image in enumerate(images, 1):
            alt = tr(f'Photo {number} of {total}', f'第 {number} 张照片，共 {total} 张')
            count = (f'<span aria-hidden="true">{number}/{total}</span>'
                     if total > 1 and platform == 'xiaohongshu' else '')
            src = preview_url(image, (620, 830))
            slides.append(f'<figure><img draggable="false" alt="{alt}" src="{src}">{count}</figure>')

        if platform == 'weibo':
            grid_columns = 1 if total == 1 else 2 if total in (2, 4) else 3
            media = f'<div class="delivery-phone-grid delivery-phone-grid--{grid_columns}">' + ''.join(slides) + '</div>'
        else:
            tab_stop = ' tabindex="0"' if total > 1 else ''
            hint = tr('Photo gallery. Scroll sideways for more.', '图集，可左右滚动。')
            media = f'<div class="delivery-phone-slides"{tab_stop} aria-label="{hint}">' + ''.join(slides) + '</div>'

    credit = '<p class="delivery-phone-credit">' + tr(
        'Includes concept imagery', '含概念图') + '</p>' if images and ai else ''
    if platform == 'xiaohongshu':
        return _xiaohongshu_post(phone_name, headline, body, tags, media, credit, cn=cn, photo_count=total)

    header = f'<header class="delivery-full-post-header">{escape(name)}{tr(" · Post preview", " · 预览")}</header>'
    byline = ('<div class="delivery-full-post-byline"><span aria-hidden="true">P</span>'
              + tr('PAELEAP Travel Notes', 'PAELEAP 旅行手记') + '</div>')
    copy = f'<section class="delivery-full-post-copy">{headline}{body}{tags}</section>'
    script = ''
    if platform == 'weibo':
        layout = byline + copy + media + credit
        actions = tr(('Repost', 'Comment', 'Like'), ('转发', '评论', '点赞'))
    else:
        if total > 1:
            media = (
                f'<div class="delivery-douyin-gallery">{media}'
                '<div class="delivery-douyin-pager" hidden>'
                f'<button type="button" value="-1" aria-label="{tr("Previous photo", "上一张图片")}">‹</button>'
                f'<output aria-live="polite">1 / {total}</output>'
                f'<button type="button" value="1" aria-label="{tr("Next photo", "下一张图片")}">›</button>'
                '</div></div>')
            script = _DOUYIN_PAGER
        layout = media + byline + copy + credit
        actions = tr(('Like', 'Comment', 'Save', 'Share'), ('点赞', '评论', '收藏', '分享'))
    action_row = ''.join(f'<span>{action}</span>' for action in actions)
    actions_label = tr('Post interactions preview', '图文互动示意')
    return (f'<article class="delivery-phone delivery-phone--{platform}" aria-label="{phone_name}">'
            f'{header}{layout}<footer class="delivery-full-post-actions" aria-label="{actions_label}">'
            f'{action_row}</footer></article>{script}')
