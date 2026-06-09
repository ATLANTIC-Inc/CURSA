import { forwardRef } from "react";

import type { SVGProps } from "react";

const GameIconsAxolotl = forwardRef<SVGSVGElement, SVGProps<SVGSVGElement>>(function GameIconsAxolotl(
 props,
 ref,
) {
 return (
  <svg
   ref={ref}
   viewBox="0 0 256 256"
   fill="none"
   xmlns="http://www.w3.org/2000/svg"
   aria-hidden="true"
   {...props}
  >
   <g fill="currentColor">
    <path d="M62 82c-7 8-12 18-14 29-3 14-1 30 6 42 6 10 16 18 28 24 8 4 16 6 26 7l4 18c1 4 5 8 10 8s9-4 10-8l4-18c10-1 18-3 26-7 12-6 22-14 28-24 7-12 9-28 6-42-2-11-7-21-14-29-13-15-32-23-60-23s-47 8-60 23zm18 7c10-11 25-16 42-16s32 5 42 16c5 5 9 12 11 19 2 10 1 21-4 30-4 8-12 14-21 19-10 5-21 7-28 7s-18-2-28-7c-9-5-17-11-21-19-5-9-6-20-4-30 2-7 6-14 11-19z" />
    <path d="M91 97c0 8-6 14-14 14s-14-6-14-14 6-14 14-14 14 6 14 14zm102 0c0 8-6 14-14 14s-14-6-14-14 6-14 14-14 14 6 14 14z" />
    <path d="M103 137c7-5 14-7 25-7s18 2 25 7c3 2 4 6 2 9s-6 4-9 2c-5-4-11-5-18-5s-13 1-18 5c-3 2-7 1-9-2s-1-7 2-9z" />
   </g>
   <path
    d="M92 182c10 7 23 11 36 11s26-4 36-11"
    stroke="currentColor"
    strokeWidth="10"
    strokeLinecap="round"
  />
  </svg>
 );
});

export default GameIconsAxolotl;
