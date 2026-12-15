"""Shared creator workspace framing and Review & export layout."""
from html import escape

import streamlit as st

from mobile_preview import mobile_markup
from platform_profiles import DEFAULT_PLATFORM, PLATFORM_PROFILES, platform_label
from publishing import WEB_URLS, CREATOR_URLS, export_images, has_concept_images, post_parts, render_publishing
from ui_results import render_results


def render_draft_heading(plan, label, *, destination=None):
    title = escape(plan.get('attraction') or destination or label('Current post', '当前图文'))
    saved = ''
    if plan:
        detail = label('Saved in the current session', '已保存到当前会话')
        saved = (
            f'<span class="delivery-saved" title="{detail}">'
            '<span class="delivery-saved-mark" aria-hidden="true">✓</span>'
            f'{label("Saved", "已保存")}</span>')
    st.html(f'<div class="delivery-draft-heading"><h1>{title}</h1>{saved}</div>')


def render_delivery_footer(workspace, label, go_to, *, has_copy):
    if workspace == 'text' and not has_copy:
        return
    with st.container(key='delivery_footer', horizontal=True, vertical_alignment='center'):
        if workspace == 'text':
            st.button(label('Next: Media', '下一步：配图'), key='caption_to_image',
                      on_click=go_to, args=('image',), icon=':material/arrow_forward:',
                      icon_position='right', type='primary')
        elif workspace == 'image':
            st.button(label('Back: Caption', '上一步：文案'), key='workflow_back',
                      on_click=go_to, args=('text',), type='tertiary')
            st.button(label('Next: Review & export', '下一步：核对与导出'), key='workflow_next',
                      on_click=go_to, args=('preview',), icon=':material/arrow_forward:',
                      icon_position='right', type='primary', disabled=not has_copy)
        else:
            st.button(label('Back: Media', '上一步：配图'), key='workflow_back',
                      on_click=go_to, args=('image',), type='tertiary')


def render_review_workspace(field, label, translations, lang, *, demo=False, simulate=None):
    result = st.session_state.get('result', {})
    variants = result.get('variants', [])
    if not variants:
        st.info(label('Generate a caption to preview and export your post.', '先生成文案，即可预览和导出图文。'))
        return

    plan = result.get('text_plan', {})
    draft_platform = plan.get('platform', DEFAULT_PLATFORM)
    if st.session_state.get('delivery_draft_platform') != draft_platform:
        st.session_state['delivery_draft_platform'] = draft_platform
        st.session_state['form_delivery_platform'] = draft_platform

    left, right = st.columns([.59, .41], gap=None)
    with left, st.container(key='delivery_phone_panel', border=True):
        st.html('<h2 class="delivery-panel-title">' + label('Mobile preview', '手机预览') + '</h2>')
        platform = field(st.radio, 'delivery_platform', draft_platform, label=label('Mobile platform', '预览平台'),
                         options=list(PLATFORM_PROFILES), format_func=lambda value: platform_label(value, lang),
                         horizontal=True, label_visibility='collapsed', width='stretch')
        phone = st.container()

    with right, st.container(key='delivery_export_panel', border=True):
        st.html('<h2 class="delivery-panel-title">' + label('Prepare to publish', '发布准备') + '</h2>')
        images = export_images(result, platform=platform)
        index = max(0, min(st.session_state.get('form_caption_variant', 0), len(variants) - 1))
        version = label(f'Caption {index + 1}', f'文案 {index + 1}')
        if (index == 0 and plan.get('attraction') == '乌镇西栅'
                and plan.get('highlights', [{}])[0].get('label') == '水乡风景'):
            version = label('Canal walk', '沿河慢游')
        description = platform_label(platform, lang) + ' · ' + version
        with st.popover(description, key='delivery_draft_tools',
                        help=label('Edit the caption or download individual files', '编辑文案或单独下载文件')):
            st.markdown('**' + label('Edit caption', '编辑文案') + '**')
            if len(variants) > 1:
                field(st.selectbox, 'caption_variant', 0, label=label('Preferred variation', '首选文案版本'),
                      options=list(range(len(variants))),
                      format_func=lambda value: label(f'Caption {value + 1}', f'文案 {value + 1}'))
            render_results('preview', field, label, translations, lang, export_platform=platform, export_photos=images)
            custom = plan.get('custom_answers', {})
            if any(custom.values()):
                st.markdown('**' + label('Custom editing preferences', '自定义编辑偏好') + '**')
                for key, en, zh in [('audience', 'Audience', '目标人群'), ('tone', 'Tone', '文本风格'),
                                    ('purpose', 'Purpose', '推文目的'), ('category', 'Category detail', '景区类型说明')]:
                    if custom.get(key):
                        st.text(label(en, zh) + ': ' + custom[key])
            if WEB_URLS[platform] != CREATOR_URLS[platform]:
                st.link_button(label('Open platform website', '打开平台网页版'), WEB_URLS[platform])
            with st.expander(label('Account security', '账号安全')):
                st.write(label('Sign in only on the official platform. Paeleap does not collect your login details.',
                               '请仅在官方平台登录。Paeleap 不收集账号登录信息。'))
            if demo and simulate is not None:
                st.caption(label('Demo only · Simulation does not publish a post.', '仅供演示 · 不会实际发布。'))
                st.button(label('Simulate publishing', '模拟发布'), key='wuzhen_publish',
                          disabled=result.get('image') is None, on_click=simulate, args=(platform,))

        parts = post_parts(result, st.session_state)
        concept = has_concept_images(result)
        render_publishing(parts, images, platform, label, lang, concept=concept)

    with phone:
        st.html(mobile_markup(platform, *parts, images, cn=lang == '中文', ai=concept),
                unsafe_allow_javascript=platform == 'douyin' and len(images) > 1)
