import './globals.css';
import React from 'react';

export const metadata = {
  title: '口播音频智能择优剪辑 MVP',
  description: 'Next.js + FastAPI + WhisperX MVP',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
