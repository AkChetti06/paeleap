"""Workspace navigation, framing, and caption editors for the creator studio."""
from html import escape

import streamlit as st

import wuzhen_demo
from platform_profiles import PLATFORM_PROFILES, platform_label


def render_navigation(cn):
    labels = {'text': '1 文案', 'image': '2 配图', 'preview': '3 核对与导出'} if cn else {
        'text': '1 Caption', 'image': '2 Media', 'preview': '3 Review & export'}
    return st.radio('工作区' if cn else 'Workspace', list(labels),
                    format_func=labels.get, horizontal=True, width='stretch',
                    label_visibility='collapsed', key='workspace')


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


def render_caption_editor(result, field, label):
    attraction = (result.get('text_plan', {}).get('attraction') or st.session_state.get('place')
                  or st.session_state.get('example') or '')
    variants = result.get('variants', [])
    title_label = label('Title', '标题')
    body_label = label('Caption', '正文')
    tags_label = label('Hashtags', '话题标签')

    with st.container(key='caption_editor'):
        st.html('<div class="caption-byline"><span aria-hidden="true">p.</span><div>' +
                label('PAELEAP Travel Notes', 'PAELEAP 旅行手记') + '<small>' + escape(str(attraction)) + '</small></div></div>')
        if variants:
            index = min(st.session_state.get('form_caption_variant', 0), len(variants) - 1)
            draft = variants[index]
            field(st.text_input, f'draft_{index}_title', draft['title'], label=title_label)
            field(st.text_area, f'draft_{index}_caption', draft['caption'], label=body_label, height=262)
            field(st.text_input, f'draft_{index}_hashtags', ' '.join(draft['hashtags']), label=tags_label)
        else:
            st.text_input(title_label, key='empty_caption_title', disabled=True,
                          placeholder=label('Your title appears here after generation', '生成后在此显示标题'))
            st.text_area(body_label, key='empty_caption_body', disabled=True, height=262,
                         placeholder=label('Fill in the form, then select Generate Caption.',
                                           '填写左侧资料后，点击「生成文案」。'))
            st.text_input(tags_label, key='empty_caption_tags', disabled=True,
                          placeholder=label('Hashtags appear here', '生成后在此显示话题标签'))


def _caption_html(caption):
    paragraphs = []
    for paragraph in caption.split('\n\n'):
        if not paragraph.strip():
            continue
        first, separator, rest = paragraph.partition('\n')
        if separator and first.startswith(('🛶 ', '🧵 ', '💌 ', '📍 ')):
            content = f'<strong>{escape(first)}</strong><br>' + escape(rest).replace('\n', '<br>')
        else:
            content = escape(paragraph).replace('\n', '<br>')
        paragraphs.append(f'<p>{content}</p>')
    return ''.join(paragraphs)


def render_demo_caption(result, field, label, lang):
    brief = result['text_plan']
    saved_platform = brief['platform']
    platform = st.segmented_control(
        label('Preview platform', '预览平台'), list(PLATFORM_PROFILES),
        default=saved_platform, required=True,
        format_func=lambda value: platform_label(value, lang),
        key='wuzhen_caption_platform', label_visibility='collapsed', width='stretch',
    )
    index, title, caption, hashtags = wuzhen_demo._current_draft(result)
    if platform != saved_platform:
        from template_engine import generate_drafts
        preview_brief = {**brief, 'platform': platform}
        preview = wuzhen_demo.prepare_caption(preview_brief, generate_drafts(preview_brief, mode='offline'))
        title = preview['versions'][0]['title']
        caption = preview['versions'][0]['caption']
        hashtags = ' '.join(preview['hashtags'])

    with st.container(key='wuzhen_caption_preview', height='stretch'):
        masthead = escape(brief['attraction'] + label(' · Travel notes', ' · 文旅笔记'))
        st.markdown(
            f'<article class="wuzhen-caption wuzhen-caption--{platform}">'
            f'<header><span aria-hidden="true">P</span>{masthead}</header>'
            f'<h4>{escape(title)}</h4>{_caption_html(caption)}'
            f'<div class="wuzhen-caption__tags">{escape(hashtags)}</div></article>',
            unsafe_allow_html=True,
        )
    if platform != saved_platform:
        st.caption(label('Selected publishing platform: ', '配图将使用已选平台 ') +
                   platform_label(saved_platform, lang))

    with st.container(key='wuzhen_caption_actions'):
        edit_label = label('Edit caption', '编辑文案')
        if platform == saved_platform:
            with st.popover(edit_label):
                field(st.text_input, f'draft_{index}_title', title, label=label('Title', '标题'))
                field(st.text_area, f'draft_{index}_caption', caption, label=label('Caption', '正文'), height=220)
                field(st.text_input, f'draft_{index}_hashtags', hashtags, label=label('Hashtags', '话题标签'))
        else:
            st.button(edit_label, disabled=True)
