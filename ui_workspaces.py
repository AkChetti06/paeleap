"""Presentation-only workspace navigation; stable IDs preserve shared state."""
import streamlit as st


def render_navigation(cn):
    labels = {'text': '1 文案', 'image': '2 配图', 'preview': '3 核对与导出'} if cn else {
        'text': '1 Caption', 'image': '2 Media', 'preview': '3 Review & export'}
    return st.radio('工作区' if cn else 'Workspace', list(labels),
                    format_func=labels.get, horizontal=True, width='stretch',
                    label_visibility='collapsed', key='workspace')
