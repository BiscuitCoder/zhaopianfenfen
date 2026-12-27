'use client';

import { useEffect, useRef, useState } from 'react';

const CHAPTERS = [
  { time: 0, label: '00:00', title: '杂乱原图痛点' },
  { time: 8.4, label: '00:08', title: '键盘拼音盲打' },
  { time: 11.8, label: '00:12', title: '一键按标签分文件夹' },
  { time: 15.6, label: '00:16', title: '内置本地工具箱' },
];

export function PromoVideo() {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [started, setStarted] = useState(false);
  const [activeTime, setActiveTime] = useState(0);

  const playFrom = (time?: number) => {
    const el = videoRef.current;
    if (!el) return;
    if (typeof time === 'number') {
      el.currentTime = time;
    }
    setStarted(true);
    void el.play();
  };

  useEffect(() => {
    const onRequestPlay = () => {
      document.getElementById('demo')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      playFrom(0);
    };
    window.addEventListener('promo:play', onRequestPlay);
    return () => window.removeEventListener('promo:play', onRequestPlay);
  }, []);

  const handleTimeUpdate = () => {
    const el = videoRef.current;
    if (el) setActiveTime(el.currentTime);
  };

  const activeIndex = CHAPTERS.reduce((acc, ch, idx) => (activeTime >= ch.time - 0.15 ? idx : acc), 0);

  return (
    <div className="promo-shell">
      <div className="promo-frame">
        <video
          ref={videoRef}
          className="promo-video"
          src="/media/promo-22s.mp4"
          poster="/media/promo-poster.webp"
          playsInline
          preload="metadata"
          controls={started}
          onPlay={() => setStarted(true)}
          onTimeUpdate={handleTimeUpdate}
        />

        {!started && (
          <button
            type="button"
            className="promo-play-overlay"
            onClick={() => playFrom()}
            aria-label="播放 22 秒概念演示视频"
          >
            <span className="promo-play-btn">
              <span className="promo-play-triangle" aria-hidden="true" />
              <span>播放 22 秒概念片</span>
            </span>
          </button>
        )}
      </div>

      <div className="promo-chapters" role="group" aria-label="视频章节快速跳转">
        {CHAPTERS.map((chapter, idx) => {
          const isActive = started && idx === activeIndex;
          return (
            <button
              key={chapter.label}
              type="button"
              className={`promo-chapter-btn${isActive ? ' is-active' : ''}`}
              onClick={() => playFrom(chapter.time)}
            >
              <span className="promo-chapter-time">{chapter.label}</span>
              <span className="promo-chapter-title">{chapter.title}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
