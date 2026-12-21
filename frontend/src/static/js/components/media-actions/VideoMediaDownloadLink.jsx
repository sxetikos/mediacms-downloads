import React from 'react';
import { usePopup } from '../../utils/hooks/';
import { MediaPageStore } from '../../utils/stores/';
import { csrfToken, translateString } from '../../utils/helpers/';
import { CircleIconButton, MaterialIcon, NavigationContentApp, NavigationMenuList, PopupMain } from '../_shared/';

function videoDownloadButton(text, variant) {
  return {
    itemType: 'button',
    text,
    buttonAttr: { type: 'submit', name: 'variant', value: variant },
  };
}

export function videoDownloadItems(mediaData) {
  const items = [];
  if (mediaData.video_download_url) {
    for (const [resolution, codecs] of Object.entries(mediaData.encodings_info || {})) {
      for (const [codec, encoding] of Object.entries(codecs)) {
        if (encoding.status === 'success' && encoding.progress === 100 && encoding.url && encoding.encoding_id) {
          const label = resolution + ' - ' + codec.toUpperCase() + ' (' + encoding.size + ')';
          items.push(videoDownloadButton(label, encoding.encoding_id));
        }
      }
    }

    if (mediaData.original_media_url) {
      items.push(videoDownloadButton(translateString('Original file') + ' (' + mediaData.size + ')', 'original'));
    }
  }

  if (mediaData.cover_download_url) {
    items.push({ text: translateString('Download cover'), link: mediaData.cover_download_url });
  }
  return items;
}

export function VideoDownloadOptions({ action, items }) {
  return (
    <form action={action} method="post">
      <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken() || ''} />
      <NavigationMenuList items={items} />
    </form>
  );
}

function downloadOptionsPages(action, items) {
  return {
    main: (
      <div className="main-options">
        <PopupMain>
          <VideoDownloadOptions action={action} items={items} />
        </PopupMain>
      </div>
    ),
  };
}

export function VideoMediaDownloadLink() {
  const [popupContentRef, PopupContent, PopupTrigger] = usePopup();

  const mediaData = MediaPageStore.get('media-data');
  const items = videoDownloadItems(mediaData);
  if (!items.length) {
    return null;
  }

  return (
    <div className="video-downloads hidden-only-in-small" data-action-tooltip={translateString('Download')}>
      <PopupTrigger contentRef={popupContentRef}>
        <button>
          <CircleIconButton type="span">
            <MaterialIcon type="arrow_downward" />
          </CircleIconButton>
          <span>{translateString("DOWNLOAD")}</span>
        </button>
      </PopupTrigger>

      <div className="nav-page-main">
        <PopupContent contentRef={popupContentRef}>
          <NavigationContentApp
            pageChangeCallback={null}
            initPage="main"
            focusFirstItemOnPageChange={false}
            pages={downloadOptionsPages(mediaData.video_download_url, items)}
            pageChangeSelector={'.change-page'}
            pageIdSelectorAttr={'data-page-id'}
          />
        </PopupContent>
      </div>
    </div>
  );
}
