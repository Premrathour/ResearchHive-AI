import { BookOpen, Globe2, FileText, ChartNoAxesCombined } from "lucide-react";

// Static, illustrative circuit diagram. None of the lights represent run states.
const slab =
  "M-194 -10 Q-212 0 -194 10 L-18 105 Q0 115 18 105 L194 10 Q212 0 194 -10 L18 -105 Q0 -115 -18 -105 Z";
const front =
  "M-203 0 Q-203 5 -194 10 L-18 105 Q0 115 18 105 L194 10 Q203 5 203 0";
const hex = "M0 -26 23 -13 23 13 0 26 -23 13 -23 -13Z";
const rays = Array.from({ length: 38 }, (_, i) => i - 19);
const satellites = [
  { x: 88, y: 150, icon: Globe2, line: "M88 150 V207 L186 260" },
  { x: 585, y: 120, icon: BookOpen, line: "M585 120 V191 L480 248" },
  { x: 108, y: 398, icon: FileText, line: "M108 398 V353 L194 306" },
  { x: 583, y: 377, icon: ChartNoAxesCombined, line: "M583 377 V320 L497 273" },
];

function Layer({ y, top = false }: { y: number; top?: boolean }) {
  return (
    <g transform={`translate(336 ${y})`}>
      <path
        d={slab}
        fill="#6636ff"
        filter="url(#blur)"
        opacity=".68"
        transform="translate(0 17)"
      />
      <path
        d={slab}
        fill="#231962"
        stroke="#8966ff"
        transform="translate(0 16)"
      />
      <path
        d={
          front +
          " V16 Q203 21 194 26 L18 121 Q0 131 -18 121 L-194 26 Q-203 21 -203 16 Z"
        }
        fill="url(#edge)"
        stroke="#a187ff"
        strokeWidth=".8"
      />
      {[5, 11, 15].map((d) => (
        <path
          key={d}
          d={front}
          transform={`translate(0 ${d})`}
          stroke={d === 11 ? "#cebaff" : "#6847fd"}
          strokeWidth={d === 11 ? 1.6 : 0.8}
          fill="none"
          opacity={d === 11 ? 0.7 : 0.9}
        />
      ))}
      <path
        d={slab}
        fill={top ? "url(#cap)" : "url(#board)"}
        stroke="url(#rim)"
        strokeWidth="2"
      />
      <path d={slab} fill="url(#mesh)" opacity=".5" />
      <path
        d={slab}
        transform="scale(.955)"
        stroke="#ac98ff"
        fill="none"
        opacity=".45"
      />
      <path
        d={slab}
        transform="scale(.88)"
        stroke="#c8b7ff"
        strokeDasharray="2 5"
        fill="none"
        opacity=".55"
      />
      <g transform="scale(1 .54) rotate(45)">
        {Array.from({ length: 4 }, (_, i) => (
          <g key={i} transform={`rotate(${i * 90})`}>
            {Array.from({ length: 11 }, (_, j) => (
              <g key={j} transform={`translate(${(j - 5) * 18} 0)`}>
                <path
                  d={`M0 130 v-${18 + (j % 3) * 10} l${j < 5 ? 13 : -13} -13 v-22`}
                  fill="none"
                  stroke="#af9cff"
                  strokeWidth="1"
                  opacity=".55"
                />
                <circle cy="130" r={j % 2 ? 1.4 : 2.2} fill="#e6ddff" />
              </g>
            ))}
          </g>
        ))}
      </g>
      <path d={front} fill="none" stroke="url(#rim)" strokeWidth="2.4" />
      <g stroke="#e6dcff" strokeWidth="2.4">
        {[0, 1, 2, 3, 4].map((i) => (
          <path key={i} d={`M${116 + i * 6} ${60 - i * 3.24}v4`} />
        ))}
      </g>
      <ellipse
        cy="1"
        rx="110"
        ry="50"
        fill="#773eff"
        opacity=".86"
        filter="url(#blur)"
      />
    </g>
  );
}

export function HiveIllustration() {
  return (
    <svg
      className="hive-art"
      viewBox="0 0 672 536"
      fill="none"
      aria-hidden="true"
    >
      <defs>
        <filter id="blur" x="-80%" y="-150%" width="260%" height="400%">
          <feGaussianBlur stdDeviation="20" />
        </filter>
        <filter id="shine" x="-150%" y="-150%" width="400%" height="400%">
          <feGaussianBlur stdDeviation="4" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <radialGradient id="mist">
          <stop stopColor="#6932f7" stopOpacity=".55" />
          <stop offset="1" stopColor="#5730e5" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="fade">
          <stop stopColor="white" />
          <stop offset=".72" stopColor="white" stopOpacity=".65" />
          <stop offset="1" stopColor="white" stopOpacity="0" />
        </radialGradient>
        <mask id="halo">
          <ellipse cx="336" cy="284" rx="381" ry="264" fill="url(#fade)" />
        </mask>
        <linearGradient id="rim">
          <stop stopColor="#7c56ff" />
          <stop offset=".39" stopColor="#b39aff" />
          <stop offset=".5" stopColor="#fff" />
          <stop offset=".62" stopColor="#ae82ff" />
          <stop offset="1" stopColor="#816bff" />
        </linearGradient>
        <linearGradient id="edge">
          <stop stopColor="#7050d9" />
          <stop offset=".05" stopColor="#2b215d" />
          <stop offset=".45" stopColor="#5225d0" />
          <stop offset=".5" stopColor="#ad92ff" />
          <stop offset=".54" stopColor="#5b2ef5" />
          <stop offset=".96" stopColor="#29195e" />
          <stop offset="1" stopColor="#865eff" />
        </linearGradient>
        <linearGradient id="cap" x2=".5" y2="1">
          <stop stopColor="#211a50" />
          <stop offset=".55" stopColor="#4930a0" />
          <stop offset="1" stopColor="#241958" />
        </linearGradient>
        <radialGradient id="board">
          <stop stopColor="#a08aff" />
          <stop offset=".62" stopColor="#4e29ce" />
          <stop offset="1" stopColor="#161333" />
        </radialGradient>
        <linearGradient id="beam" x1="0" x2="0" y2="1">
          <stop stopColor="#e6caff" stopOpacity=".06" />
          <stop offset="1" stopColor="#9775ff" />
        </linearGradient>
        <linearGradient id="chip" x2="1" y2="1">
          <stop stopColor="#35296a" />
          <stop offset="1" stopColor="#121027" />
        </linearGradient>
        <pattern
          id="mesh"
          width="32"
          height="17.28"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M0 0 32 17.28M32 0 0 17.28"
            stroke="#a095ea"
            strokeWidth=".55"
          />
        </pattern>
      </defs>
      <ellipse
        cx="336"
        cy="266"
        rx="337"
        ry="262"
        fill="url(#mist)"
        opacity=".7"
      />
      <g mask="url(#halo)">
        <g stroke="#937bff" strokeWidth=".72" opacity=".35">
          {rays.map((i) => (
            <path
              key={i}
              d={`M-65 ${100 + i * 34}l820 443 M-65 ${543 + i * 34}l820 -443`}
            />
          ))}
        </g>
        {Array.from({ length: 186 }, (_, i) => (
          <circle
            key={i}
            cx={(i * 179) % 670}
            cy={(i * i * 73 + i * 19) % 535}
            r={i % 6 === 0 ? 2 : 0.95}
            fill={i % 4 ? "#9e84ff" : "#f1dfff"}
            opacity={0.4 + (0.6 * (i % 5)) / 5}
          />
        ))}
        <g stroke="#9a78ff" strokeWidth="1.25" opacity=".65">
          <path d="M-10 276 85 327 210 260 M30 292 80 319 154 279 M217 91V23L136 -21M362 478v57M633 243 509 310M676 255 562 317v127" />
          <path
            d="M-5 205 203 317 M-10 443 172 345 M314 481V542M515 209 701 109 M523 402 653 472 M388 95V57L505 -6"
            strokeDasharray="4 5"
          />
        </g>
      </g>
      {satellites.map(({ x, y, icon: Icon, line }) => (
        <g key={x}>
          <path
            d={line}
            stroke="#8766ff"
            strokeWidth="1.6"
            filter="url(#shine)"
          />
          <circle
            cx={x}
            cy={y}
            r="38"
            fill="#7946ff"
            opacity=".35"
            filter="url(#blur)"
          />
          <g transform={`translate(${x - 26} ${y - 26})`}>
            <rect
              width="52"
              height="52"
              rx="13"
              fill="url(#chip)"
              stroke="#8372d7"
            />
            <rect
              x="4"
              y="4"
              width="44"
              height="44"
              rx="10"
              stroke="#8e69ff"
              opacity=".22"
            />
            <Icon x={14} y={14} size={24} color="#d4c6ff" strokeWidth={1.65} />
          </g>
        </g>
      ))}
      <Layer y={344} />
      {[0, 1].map((i) => (
        <g key={i}>
          <g transform={`translate(336 ${344 - i * 89})`}>
            {Array.from({ length: 45 }, (_, j) => {
              const x = (j - 22) * 8,
                y = 93 - Math.abs(x) * 0.54;
              return (
                <g key={j}>
                  <path
                    d={`M${x} ${y - 86}v87`}
                    stroke="url(#beam)"
                    strokeWidth={j % 7 === 1 ? 2 : 0.8}
                    opacity={j % 3 ? 0.5 : 0.88}
                  />
                  <circle
                    cx={x}
                    cy={y - ((j * 29 + i * 13) % 72)}
                    r={j % 5 === 0 ? 2.4 : 1.25}
                    fill="#eee4ff"
                    filter="url(#shine)"
                  />
                </g>
              );
            })}
          </g>
          <Layer y={255 - i * 89} top={i === 1} />
        </g>
      ))}
      <g transform="translate(336 162) scale(1 .62)">
        <circle r="104" stroke="#b195ff" opacity=".64" />
        <circle r="92" stroke="#d4bcff" strokeDasharray="1 6" />
        <circle r="85" fill="#8346ff" filter="url(#blur)" />
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <g
            key={i}
            transform={i ? `rotate(${i * 60}) translate(52 0)` : undefined}
          >
            <path
              d={hex}
              fill={i ? "#8950fd" : "#cbb5ff"}
              stroke="#e2d2ff"
              strokeWidth="3.5"
              filter="url(#shine)"
            />
            <path
              d={hex}
              transform="scale(.82)"
              fill={i ? "#6534ed" : "#efe7ff"}
              stroke="#c2a5ff"
              strokeWidth="1.5"
            />
          </g>
        ))}
      </g>
      {[
        [134, 179],
        [538, 267],
        [336, 454],
        [88, 207],
        [585, 191],
        [108, 353],
        [583, 320],
        [213, 300],
        [420, 390],
        [161, 367],
        [487, 136],
        [217, 91],
        [388, 57],
      ].map(([cx, cy]) => (
        <circle
          key={cx}
          cx={cx}
          cy={cy}
          r="3"
          fill="white"
          stroke="#b08bff"
          filter="url(#shine)"
        />
      ))}
    </svg>
  );
}
