"""Browser controls for the media and export workspaces."""
from base64 import b64encode
from io import BytesIO

import streamlit as st


def preview_url(image, bounds):
    picture = image.convert('RGB')
    picture.thumbnail(bounds)
    output = BytesIO()
    picture.save(output, 'JPEG', quality=86, optimize=True)
    return 'data:image/jpeg;base64,' + b64encode(output.getvalue()).decode('ascii')


album_control = st.components.v2.component(
    'paeleap_album',
    html='<ol class="delivery-album"></ol>',
    js="""
export default function ({parentElement, data, setTriggerValue}) {
  const list = parentElement.querySelector('ol');
  const photos = data.photos;
  list.replaceChildren();
  list.setAttribute('aria-label', data.label);

  function move(from, to) {
    if (from < 0 || to < 0 || from === to || to >= photos.length) return;
    const order = photos.map(photo => photo.id);
    const [moved] = order.splice(from, 1);
    order.splice(to, 0, moved);
    setTriggerValue('order', order);
  }

  photos.forEach((photo, index) => {
    const entry = document.createElement('li');
    entry.className = 'delivery-photo-entry';
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'delivery-photo';
    row.setAttribute('aria-pressed', String(index === 0));
    const pageName = photo.page + ' · ' + photo.name;
    row.setAttribute('aria-label', index === 0 ? pageName : data.setCover + ': ' + pageName);
    row.title = index === 0 ? data.keys : data.setCover + ' · ' + data.keys;
    row.innerHTML = '<span class="delivery-grip" aria-hidden="true"></span>' +
      '<img alt="" draggable="false"><span class="delivery-photo-no"></span>' +
      '<span class="delivery-photo-name"></span><span class="delivery-cover-tag"></span>';
    row.querySelector('img').src = photo.thumbnail;
    row.querySelector('.delivery-photo-no').textContent = String(index + 1).padStart(2, '0');
    row.querySelector('.delivery-photo-name').textContent = photo.name;
    const page = row.querySelector('.delivery-cover-tag');
    page.classList.toggle('delivery-page-label', index !== 0);
    page.textContent = photo.page;
    let skipClick = false;
    row.addEventListener('pointerdown', () => { skipClick = false; });
    row.addEventListener('click', () => {
      if (!skipClick) move(index, 0);
    });
    row.addEventListener('keydown', event => {
      if (!event.altKey || !['ArrowUp', 'ArrowDown'].includes(event.key)) return;
      event.preventDefault();
      move(index, index + (event.key === 'ArrowUp' ? -1 : 1));
    });
    const grip = row.querySelector('.delivery-grip');
    let drag = null;
    grip.addEventListener('pointerdown', event => {
      if (event.button !== 0 || photos.length < 2) return;
      const rows = [...list.querySelectorAll('.delivery-photo')];
      const centers = rows.map(item => {
        const rect = item.getBoundingClientRect();
        return rect.top + rect.height / 2;
      });
      drag = {id: event.pointerId, start: event.clientY, rows, centers, target: index};
      grip.setPointerCapture(event.pointerId);
    });
    function previewDrag(event) {
      if (!drag || drag.id !== event.pointerId) return;
      const offset = event.clientY - drag.start;
      if (!skipClick && Math.abs(offset) < 6) return;
      skipClick = true;
      const center = drag.centers[index] + offset;
      drag.target = drag.centers.reduce((best, value, candidate) =>
        Math.abs(value - center) < Math.abs(drag.centers[best] - center) ? candidate : best, index);
      drag.rows.forEach((item, candidate) =>
        item.classList.toggle('is-drop-target', candidate === drag.target && candidate !== index));
      row.classList.add('is-dragging');
      row.style.translate = '0 ' + offset + 'px';
    }
    function finishDrag(event) {
      if (!drag || drag.id !== event.pointerId) return;
      if (event.type === 'pointerup') previewDrag(event);
      const target = drag.target;
      drag.rows.forEach(item => item.classList.remove('is-drop-target'));
      row.classList.remove('is-dragging');
      row.style.translate = '';
      drag = null;
      if (event.type === 'pointerup' && skipClick) move(index, target);
    }
    grip.addEventListener('pointermove', previewDrag);
    grip.addEventListener('pointerup', finishDrag);
    grip.addEventListener('pointercancel', finishDrag);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'delivery-photo-remove';
    remove.title = data.delete + ' ' + photo.page;
    remove.setAttribute('aria-label', data.delete + ' ' + pageName);
    remove.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" ' +
      'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2m3 0-.7 12a1 1 0 0 1-1 1H7.7a1 1 0 0 1-1-1L6 7m4 4v5m4-5v5"/></svg>';
    remove.addEventListener('click', () => setTriggerValue('delete', photo.id));
    entry.append(row, remove);
    list.append(entry);
  });
}
""",
    isolate_styles=False,
)


copy_control = st.components.v2.component(
    'paeleap_copy',
    html="""
<div class="delivery-copy">
  <button type="button">
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
      <rect x="8" y="8" width="13" height="13" rx="3"></rect>
      <path d="M16 8V6a3 3 0 0 0-3-3H6a3 3 0 0 0-3 3v7a3 3 0 0 0 3 3h2"></path>
    </svg>
    <span></span>
  </button>
  <textarea readonly hidden></textarea>
  <span class="delivery-visually-hidden" role="status"></span>
</div>
""",
    js="""
export default function ({parentElement, data}) {
  const button = parentElement.querySelector('button');
  const label = button.querySelector('span');
  const fallback = parentElement.querySelector('textarea');
  const status = parentElement.querySelector('[role="status"]');
  label.textContent = data.label;
  button.disabled = !data.text;
  fallback.value = data.text;
  fallback.hidden = true;
  fallback.setAttribute('aria-label', data.manual);
  status.textContent = '';

  button.onclick = async () => {
    let copied = false;
    try {
      await navigator.clipboard.writeText(data.text);
      copied = true;
    } catch {
      fallback.hidden = false;
      fallback.focus();
      fallback.select();
      copied = document.execCommand('copy');
      fallback.hidden = copied;
      if (copied) button.focus();
    }
    label.textContent = copied ? data.copied : data.manual;
    status.textContent = label.textContent;
  };
}
""",
    isolate_styles=False,
)
