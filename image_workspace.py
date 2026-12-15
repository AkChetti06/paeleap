"""Media workspace: order photos and preview the crop used for export."""
from hashlib import sha256
from html import escape
from uuid import uuid4

import streamlit as st

from delivery_components import album_control, preview_url
from image_brief import DEFAULTS, VISUAL_STYLES, build_image_brief
from local_photo import (adapt_photo, decode_photo, post_photos, remove_album_page,
                         remove_photo, restore_album_page, save_photo_order)
from platform_profiles import DEFAULT_PLATFORM, PLATFORM_PROFILES, platform_label
from xiaohongshu_templates import STYLE_IDS, template_for
from wuzhen_demo import IMAGE_DIR, WUZHEN


STYLE_LABELS = {
    'natural': ('自然清新', 'Fresh scenery'),
    'heritage': ('人文纪实', 'Cultural detail'),
    'experience': ('活力体验', 'Lively experience'),
}
MOODS = {
    'auto': ('帮我搭配', 'Match for me', {'light': 'auto', 'palette': 'auto'}),
    'fresh': ('清新明亮', 'Fresh & bright', {'light': 'soft', 'palette': 'cool'}),
    'warm': ('温暖柔和', 'Warm & soft', {'light': 'golden', 'palette': 'warm'}),
    'calm': ('安静自然', 'Calm & natural', {'light': 'overcast', 'palette': 'natural'}),
}
SIZES = {'3:4': ('3:4 竖图', '3:4 Portrait'), '1:1': ('1:1 方图', '1:1 Square'),
         '16:9': ('16:9 横图', '16:9 Landscape')}

SAMPLE_FILES = (
    ('wuzhen-canal.jpg', 'Xizha stone bridge', '西栅石桥'),
    ('wuzhen-dyehouse.jpg', 'Indigo printed cloth', '蓝印花布'),
    ('wuzhen-blue-hour.jpg', 'Canal at dusk', '水巷暮色'),
)


def simple_selections(style, mood, ratio, has_photo=False, use_portrait=False):
    return {**DEFAULTS, **MOODS[mood][2], 'ratio': ratio,
            'mode': 'reference' if has_photo else 'concept',
            'people': 'portrait' if use_portrait else 'none',
            'treatment': 'subtle'}


def _has_reference_image(result):
    return result.get('image') is not None and result.get('image_source') in (None, 'local_upload')


def selected_caption(state):
    variants = state.get('result', {}).get('variants', [])
    if not variants:
        return ''
    index = max(0, min(state.get('form_caption_variant', 0), len(variants) - 1))
    draft = variants[index]
    return '\n'.join(state.get(f'form_draft_{index}_{part}', draft.get(part, '')) for part in ('title', 'caption'))


def _read_sample():
    photos = []
    for asset, name, name_zh in SAMPLE_FILES:
        content = (IMAGE_DIR / asset).read_bytes()
        photos.append(dict(digest=sha256(content).hexdigest(), name=name, name_zh=name_zh,
                           image=decode_photo(content), source='bundled_ai_concept', asset=asset))
    return photos


def _prepare_album(result):
    """Bring older single-image drafts into the same ordered album as new pages."""
    photos = result.get('photos', [])
    if photos and not result.get('manual_photo_order'):
        assigned = post_photos(result)
        assigned_ids = {photo['digest'] for photo in assigned}
        ordered = assigned + [photo for photo in photos if photo['digest'] not in assigned_ids]
        save_photo_order(result, list({photo['digest']: photo for photo in ordered}.values()))
    elif not photos and result.get('image') is not None:
        source = result.get('image_source') or 'local_upload'
        name, name_zh = ('Generated image', '生成图片') if source == 'ai_generated' else ('Cover image', '封面图片')
        plan = result.get('image_plan') or {}
        save_photo_order(result, [dict(digest=st.session_state.get('photo_digest') or uuid4().hex,
                                       name=name, name_zh=name_zh, image=result['image'],
                                       source=source, plan=plan, asset=plan.get('asset'))])


def _add_photos(result, uploads, label):
    photos = list(result.get('photos', []))
    digests = {photo['digest'] for photo in photos}
    count_before = len(photos)
    for upload in uploads:
        data = upload.getvalue()
        digest = sha256(data).hexdigest()
        if digest in digests:
            continue
        try:
            image = decode_photo(data)
        except ValueError:
            st.error(label('Cannot read photo: ', '无法读取照片：') + upload.name)
            continue
        photos.append(dict(digest=digest, name=upload.name, image=image, source='local_upload'))
        digests.add(digest)
    if len(photos) != count_before:
        save_photo_order(result, photos)
        return True
    return False


def _clear_portrait():
    if st.session_state.get('portrait_upload') is None:
        st.session_state.pop('portrait_reference', None)
        st.session_state.pop('portrait_bytes', None)


def _render_album(result, label, lang_index, *, example):
    photos = result.get('photos', [])
    if photos:
        items = [
            {'id': photo['digest'],
             'name': photo.get('name_zh', photo['name']) if lang_index == 0 else photo['name'],
             'page': label('Cover', '封面') if number == 1 else label(f'Page {number}', f'第 {number} 页'),
             'thumbnail': preview_url(photo['image'], (240, 190))}
            for number, photo in enumerate(photos, 1)
        ]
        event = album_control(
            data={'photos': items, 'label': label('Photo order', '照片顺序'),
                  'delete': label('Delete', '删除'), 'setCover': label('Set cover', '设为封面'),
                  'keys': label('Use Alt + Up or Down to reorder', '可使用 Alt + 上下方向键排序')},
            key='delivery_album', on_order_change=lambda: None, on_delete_change=lambda: None)
        photo_id = event.get('delete')
        if isinstance(photo_id, str) and remove_album_page(result, photo_id):
            st.rerun()
        ordered = event.get('order')
        by_id = {photo['digest']: photo for photo in photos}
        if (isinstance(ordered, list) and len(ordered) == len(by_id)
                and all(isinstance(item, str) for item in ordered)
                and set(ordered) == by_id.keys() and ordered != list(by_id)):
            save_photo_order(result, [by_id[item] for item in ordered])
            st.rerun()
        if len(photos) > 1:
            st.html('<p class="delivery-sort-help">' + label(
                'Drag to reorder. The first page is the cover.', '拖动图片调整顺序，第一张为封面。') + '</p>')
    else:
        st.html('<p class="delivery-sort-help">' + label(
            'Add or generate a photo to start the album.', '添加或生成图片，开始制作图集。') + '</p>')
        if example and st.button(label('Use Wuzhen example images', '使用乌镇示例图片'),
                                 key='delivery_example_photos', type='tertiary'):
            try:
                save_photo_order(result, _read_sample())
            except (ValueError, OSError):
                st.error(label('The example photos could not be loaded.', '暂时无法载入示例图片。'))
            else:
                st.rerun()
    if 'removed_photo' in result:
        st.button(label('Undo image deletion', '撤销删除图片'), key='undo_photo_delete',
                  on_click=restore_album_page, args=(result,), type='tertiary')


def _render_image_options(result, brief, field, label, index, ratio, *, demo):
    """Keep the existing optional image brief and provider flow behind disclosure."""
    from zao_image import ZaoImageError, enabled as zao_enabled, generate_image as zao_generate

    subjects = list(dict.fromkeys(h['label'] for h in brief.get('highlights', []) if h.get('label')))
    subjects = subjects or [brief['attraction']]
    context = (brief['attraction'], tuple(brief.get('selected_fact_ids', [])))
    if st.session_state.get('simple_image_context') != context:
        st.session_state['simple_image_context'] = context
        st.session_state['form_image_subject_choice'] = subjects[0]
        match = template_for(brief)
        st.session_state['form_image_template'] = STYLE_IDS[match['id']] if match else 'natural'
    if st.session_state.get('form_image_subject_choice') not in [*subjects, 'custom']:
        st.session_state['form_image_subject_choice'] = subjects[0]

    with st.expander(label('More image options', '更多配图选项'), key='media_image_options'):
        style = field(st.radio, 'image_template', 'natural',
                      label=label('Image style', '图片风格'), options=list(VISUAL_STYLES),
                      format_func=lambda value: STYLE_LABELS[value][index], horizontal=True)
        subject = field(st.selectbox, 'image_subject_choice', subjects[0],
                        label=label('Main subject', '主要突出什么？'), options=[*subjects, 'custom'],
                        format_func=lambda value: label('Something else…', '自己填写…') if value == 'custom' else value)
        if subject == 'custom':
            subject = field(st.text_input, 'image_subject', subjects[0],
                            label=label('Describe the subject', '写下你想突出的内容'), max_chars=160)
        mood = field(st.selectbox, 'image_mood', 'auto', label=label('Mood', '想要什么感觉？'),
                     options=list(MOODS), format_func=lambda value: MOODS[value][index])
        notes = field(st.text_area, 'image_notes', '', label=label('Image notes', '补充想法'),
                      max_chars=600, height=80)
        if result.get('image') is not None or result.get('photos'):
            st.button(label('Remove all photos', '移除全部配图'), key='remove_photo', on_click=remove_photo)
        use_portrait = field(st.checkbox, 'image_use_portrait', False,
                             label=label('Add a portrait reference', '添加人物参考照片'))
        if use_portrait:
            st.caption(label('The portrait stays in this session and is never sent to the model.',
                             '人物照片仅保留在当前会话，不发送给模型。'))
            portrait = st.file_uploader(label('Portrait reference', '人物参考照片'),
                                       type=['png', 'jpg', 'jpeg', 'webp'], max_upload_size=20,
                                       key='portrait_upload', on_change=_clear_portrait)
            if portrait is not None:
                data = portrait.getvalue()
                try:
                    size = decode_photo(data).size
                except ValueError:
                    st.session_state.pop('portrait_reference', None)
                    st.session_state.pop('portrait_bytes', None)
                    st.error(label('Cannot read this portrait.', '无法读取人物照片。'))
                else:
                    st.session_state['portrait_reference'] = {
                        'sha256': sha256(data).hexdigest(), 'size': list(size), 'role': 'foreground_portrait'}
                    st.session_state['portrait_bytes'] = data
            if st.session_state.get('portrait_bytes'):
                st.image(st.session_state['portrait_bytes'], width=150)

        provider_available = not demo and zao_enabled()
        if provider_available:
            st.caption(label(
                'Each generation adds a page. Only the written brief goes to the image service, and charges may apply. Images stay in this session.',
                '每次生成会新增一页。仅将文字方案发送到图片服务，可能产生费用。图片保留在当前会话。'))
        generate = st.button(label('Generate image', '生成图片'), key='generate_image', type='primary',
                             disabled=not (provider_available and not use_portrait and subject.strip()))
        # The provider takes a text-only brief, even when the album includes uploads.
        has_reference = not generate and _has_reference_image(result)
        reference = {'sha256': st.session_state.get('photo_digest', ''),
                     'size': list(result['image'].size), 'role': 'place_reference'} if has_reference else None
        try:
            image_plan = build_image_brief(
                brief, selected_caption(st.session_state), style,
                selections=simple_selections(style, mood, ratio, has_reference, use_portrait),
                subject=subject, notes=notes, reference=reference,
                portrait=st.session_state.get('portrait_reference') if use_portrait else None)
        except ValueError as exc:
            result.pop('visual_brief', None)
            st.info(str(exc))
            return
        result['visual_brief'] = image_plan
        if generate:
            try:
                with st.spinner(label('Generating your image…', '正在生成图片…')):
                    generated = zao_generate(image_plan['image_prompt'], ratio)
                    generated = adapt_photo(generated, ratio, 'pad')
            except ZaoImageError as exc:
                st.error(label('Image generation failed. ', '图片生成失败。') + str(exc))
            else:
                photo = dict(digest=uuid4().hex, name='Generated image', name_zh='生成图片',
                             image=generated, source='ai_generated',
                             plan={**image_plan, 'status': 'generated', 'provider': 'ZaoAPI'})
                save_photo_order(result, [*result.get('photos', []), photo])
                st.toast(label('Generated image added to the album', '已将生成图片加入图文'))
                st.rerun()


def render_image_workspace(field, label, lang, *, demo=False):
    result = st.session_state.get('result', {})
    brief = result.get('text_plan', {})
    if not brief:
        st.info(label('Generate a caption to start adding photos.', '请先生成文案，再添加配图。'))
        return
    _prepare_album(result)

    if demo and not result.get('manual_photo_order') and result.get('image') is None:
        try:
            save_photo_order(result, _read_sample())
        except (ValueError, OSError):
            st.warning(label('The example photos could not be loaded.', '暂时无法载入示例图片。'))

    index = 0 if lang == '中文' else 1
    platform = brief.get('platform', DEFAULT_PLATFORM)
    settings = result.get('image_settings', {})
    if settings.get('platform') != platform:
        st.session_state['form_image_ratio'] = PLATFORM_PROFILES[platform]['recommendations']['default_ratio']
        st.session_state['form_image_fit'] = 'crop'
    left, right = st.columns([.393, .607], gap=None)
    with left:
        materials = st.container(key='delivery_materials', border=True)
    with right, st.container(key='delivery_cover', border=True):
        st.html('<h2 class="delivery-panel-title">' + label('Cover preview', '封面预览') + '</h2>')
        with st.container(key='delivery_crop_bar', horizontal=True, vertical_alignment='center', gap='small'):
            st.html('<span class="delivery-ratio-label">' + label('Aspect ratio', '图片比例') + '</span>',
                    width='content')
            with st.container(width=230):
                ratio = field(st.selectbox, 'image_ratio', '3:4', label=label('Aspect ratio', '图片比例'),
                              options=list(SIZES), format_func=lambda value: SIZES[value][index],
                              label_visibility='collapsed')
            fit = field(st.radio, 'image_fit', 'crop', label=label('Photo fitting', '图片适配方式'),
                        options=['crop', 'pad'], format_func=lambda value: {
                            'crop': label('Crop', '裁切'), 'pad': label('Pad', '留白')}[value],
                        horizontal=True, label_visibility='collapsed', width='content')
        preview = st.container(key='delivery_cover_view', gap=None)
    result['image_settings'] = {'platform': platform, 'ratio': ratio, 'fit': fit}

    with materials:
        st.html('<h2 class="delivery-panel-title">' + label('Post media', '图文素材') + '</h2>')
        with st.popover(label('Add destination photos', '添加景区照片'), icon=':material/upload:',
                        width='stretch', key='delivery_add'):
            epoch = st.session_state.get('photo_epoch', 0)
            uploads = st.file_uploader(label('Destination photos', '景区照片'), type=['png', 'jpg', 'jpeg', 'webp'],
                                       max_upload_size=20, accept_multiple_files=True, key=f'delivery_upload_{epoch}')
            if st.button(label('Add to post', '添加到图文'), disabled=not uploads, type='primary'):
                if _add_photos(result, uploads, label):
                    st.toast(label('Photos added', '已添加照片'))

        with st.container(key='media_album_area', gap=None):
            _render_album(result, label, index, example=brief['attraction'] == WUZHEN)
        _render_image_options(result, brief, field, label, index, ratio, demo=demo)

    with preview:
        image = result.get('image')
        if image is not None:
            fitted = adapt_photo(image, ratio, fit)
            url = preview_url(fitted, (1100, 1100))
            alt = escape(label('Cover crop for ', '封面裁切预览：') + brief['attraction'])
            stage = f'<img src="{url}" alt="{alt}">'
        else:
            stage = '<span>' + label('Your cover appears here', '封面预览将在此显示') + '</span>'
        st.html(f'<div class="delivery-cover-stage">{stage}</div>')
        metadata = platform_label(platform, lang) + ' · ' + SIZES[ratio][index]
        if result.get('image_source') in ('bundled_ai_concept', 'ai_generated'):
            metadata += label(' · Concept image', ' · 概念图')
        st.html(f'<p class="delivery-image-meta">{escape(metadata)}</p>')
