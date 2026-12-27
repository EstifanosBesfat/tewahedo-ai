import type { Notice } from "./messages.ts";

export function NoticeText({ notice }: { notice: Notice }) {
  return (
    <div className="flex flex-col gap-1">
      <p className="text-lg font-semibold text-pine-dark">{notice.title}</p>
      <p className="text-base leading-relaxed">{notice.text}</p>
    </div>
  );
}
