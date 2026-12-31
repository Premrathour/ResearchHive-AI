import Link from "next/link";
import Image from "next/image";

export function Brand() {
  return (
    <Link
      href="/"
      className="inline-flex shrink-0 items-center gap-2.5 text-[19px] font-[660] tracking-[-.045em]"
    >
      <Image src="/icon.svg" alt="" width={32} height={32} unoptimized />
      <span>
        ResearchHive <span className="text-accent">AI</span>
      </span>
    </Link>
  );
}
