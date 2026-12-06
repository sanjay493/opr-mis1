'use client';

import GlobalNavbar from '@/components/GlobalNavbar';

// Doodlepad whiteboard: a prebuilt Vite app copied from D:\Craft Anything\app\dist
// into public/whiteboard/. Drawings stay in the browser's IndexedDB.
// To update: `npm run build` there, then copy dist/ over public/whiteboard/.
export default function WhiteboardPage() {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <GlobalNavbar />
      <iframe
        src="/whiteboard/index.html"
        title="Whiteboard"
        style={{ flex: 1, width: '100%', border: 0 }}
      />
    </div>
  );
}
