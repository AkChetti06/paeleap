"""Local-only photo validation and state. No generation or external requests."""
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
import streamlit as st

IMAGE_SIZES = {'3:4': (1080, 1440), '1:1': (1080, 1080), '16:9': (1440, 810)}


def adapt_photo(image, ratio, method):
    """Fit a copy of an uploaded photo to the same pixels used for preview and export."""
    size = IMAGE_SIZES[ratio]
    if method == 'crop':
        return ImageOps.fit(image.convert('RGB'), size, method=Image.Resampling.LANCZOS)
    if method == 'pad':
        return ImageOps.pad(image.convert('RGB'), size, method=Image.Resampling.LANCZOS, color='white')
    raise ValueError('Unknown image fitting method')


def decode_photo(data):
    if len(data) > 20 * 1024 * 1024:
        raise ValueError('Photo exceeds 20 MB')
    try:
        with Image.open(BytesIO(data)) as source:
            if source.width * source.height > 25_000_000:
                raise ValueError('Photo exceeds 25 megapixels')
            source.load()
            return ImageOps.exif_transpose(source).convert('RGB')
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError('Invalid photo') from exc


def post_photos(result, *, brief=None):
    """Use the creator's order, or fall back to the previous highlight-based order."""
    photos = result.get('photos', [])
    if result.get('manual_photo_order'):
        return photos
    from xiaohongshu_templates import ordered_photos

    return ordered_photos(result.get('text_plan', {}) if brief is None else brief, photos)


def save_photo_order(result, photos):
    """The first photo is the cover, including for the existing Caption preview."""
    result.update(photos=photos, manual_photo_order=True)
    if not photos:
        for key in ('image', 'image_source', 'image_plan'):
            result.pop(key, None)
        st.session_state.pop('photo_digest', None)
        return
    cover = photos[0]
    result.update(
        image=cover['image'],
        image_source=cover.get('source', 'local_upload'),
        image_plan={**cover.get('plan', {}),
                    'attraction': result.get('text_plan', {}).get('attraction', ''),
                    'asset': cover.get('asset')},
    )
    st.session_state['photo_digest'] = cover['digest']


def remove_album_page(result, photo_id):
    photos = result.get('photos', [])
    for index, photo in enumerate(photos):
        if photo['digest'] == photo_id:
            result['removed_photo'] = (index, photo)
            save_photo_order(result, [*photos[:index], *photos[index + 1:]])
            return True
    return False


def restore_album_page(result):
    index, photo = result.pop('removed_photo')
    photos = result.get('photos', [])
    if all(item['digest'] != photo['digest'] for item in photos):
        save_photo_order(result, [*photos[:index], photo, *photos[index:]])


def remove_photo():
    for key in ('image', 'image_source', 'image_plan', 'photos', 'removed_photo'):
        st.session_state.get('result', {}).pop(key, None)
    st.session_state.pop('photo_digest', None)
    st.session_state['photo_epoch'] = st.session_state.get('photo_epoch', 0) + 1
