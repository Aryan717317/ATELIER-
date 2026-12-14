import React from "react";

interface ProductGlyphProps {
  motif: string;
  accentHex: string;
  colorway: string;
  size?: "sm" | "md" | "lg";
}

function getSurfaceTone(colorway: string): { fill: string; stroke: string } {
  const lc = colorway.toLowerCase();
  if (lc.includes("obsidian")) return { fill: "#232321", stroke: "#141413" };
  if (lc.includes("alabaster")) return { fill: "#EDE9E0", stroke: "#44403A" };
  if (lc.includes("titanium") || lc.includes("silver")) return { fill: "#C9C6BE", stroke: "#2D2C29" };
  if (lc.includes("sage")) return { fill: "#6B827B", stroke: "#1D322C" };
  if (lc.includes("terracotta")) return { fill: "#B85C41", stroke: "#3A1C14" };
  return { fill: "#D4CEC3", stroke: "#262422" };
}

export const ProductGlyph: React.FC<ProductGlyphProps> = ({
  motif,
  accentHex,
  colorway,
  size = "md",
}) => {
  const tone = getSurfaceTone(colorway);
  const dim = size === "lg" ? 132 : size === "sm" ? 56 : 92;

  return (
    <svg
      width={dim}
      height={dim}
      viewBox="0 0 100 100"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="transition-transform duration-300 group-hover:scale-105"
      aria-hidden="true"
    >
      {/* Subtle architectural reticle */}
      <circle cx="50" cy="50" r="42" stroke="#141413" strokeOpacity="0.08" strokeDasharray="2 3" />

      {motif === "headphone" && (
        <g>
          <path d="M24 54 C24 28, 76 28, 76 54" stroke={tone.stroke} strokeWidth="5" strokeLinecap="round" />
          <rect x="17" y="48" width="14" height="26" rx="7" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <rect x="69" y="48" width="14" height="26" rx="7" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <circle cx="24" cy="61" r="3" fill={accentHex} />
          <circle cx="76" cy="61" r="3" fill={accentHex} />
        </g>
      )}

      {motif === "earbuds" && (
        <g>
          <rect x="26" y="34" width="48" height="36" rx="16" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <line x1="26" y1="48" x2="74" y2="48" stroke={tone.stroke} strokeWidth="2" />
          <circle cx="50" cy="56" r="3.5" fill={accentHex} />
          <circle cx="40" cy="41" r="4" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="1.8" />
          <circle cx="60" cy="41" r="4" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="1.8" />
        </g>
      )}

      {(motif === "dial" || motif === "clock") && (
        <g>
          <rect x="20" y="24" width="60" height="52" rx="8" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <circle cx="50" cy="50" r="17" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="2" />
          <line x1="50" y1="50" x2="60" y2="40" stroke={accentHex} strokeWidth="2.5" strokeLinecap="round" />
          <circle cx="50" cy="50" r="2.8" fill={tone.stroke} />
          <circle cx="70" cy="34" r="2.5" fill={accentHex} />
        </g>
      )}

      {motif === "speaker" && (
        <g>
          <rect x="27" y="18" width="46" height="64" rx="6" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <circle cx="50" cy="36" r="8" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="2" />
          <circle cx="50" cy="60" r="14" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="2" />
          <circle cx="50" cy="60" r="5" fill={accentHex} />
        </g>
      )}

      {motif === "keyboard" && (
        <g>
          <rect x="14" y="34" width="72" height="32" rx="5" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          {[21, 31, 41, 51, 61, 71].map((x) => (
            <rect key={x} x={x} y="41" width="7" height="6" rx="1.2" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="1.2" />
          ))}
          {[21, 31, 41, 51, 61].map((x) => (
            <rect key={`r2-${x}`} x={x} y="50" width="7" height="6" rx="1.2" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="1.2" />
          ))}
          <rect x="70" y="50" width="8" height="6" rx="1.2" fill={accentHex} />
        </g>
      )}

      {motif === "mouse" && (
        <g>
          <rect x="33" y="20" width="34" height="60" rx="17" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <line x1="50" y1="20" x2="50" y2="44" stroke={tone.stroke} strokeWidth="2" />
          <rect x="47" y="29" width="6" height="11" rx="3" fill={accentHex} />
        </g>
      )}

      {(motif === "lamp" || motif === "lantern") && (
        <g>
          <line x1="34" y1="78" x2="66" y2="78" stroke={tone.stroke} strokeWidth="4" strokeLinecap="round" />
          <path d="M40 78 L34 44 L62 28" stroke={tone.stroke} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
          <polygon points="56,22 76,32 68,42 52,32" fill={tone.fill} stroke={tone.stroke} strokeWidth="2" />
          <circle cx="66" cy="40" r="6" fill={accentHex} fillOpacity="0.85" />
        </g>
      )}

      {(motif === "bag" || motif === "pouch") && (
        <g>
          <path d="M38 26 C38 17, 62 17, 62 26" stroke={tone.stroke} strokeWidth="3" fill="none" />
          <rect x="26" y="26" width="48" height="54" rx="9" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <line x1="26" y1="45" x2="74" y2="45" stroke={tone.stroke} strokeWidth="2" />
          <rect x="44" y="42" width="12" height="6" rx="2" fill={accentHex} />
        </g>
      )}

      {(motif === "kettle" || motif === "carafe") && (
        <g>
          <path d="M34 34 L64 34 L68 74 L30 74 Z" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" strokeLinejoin="round" />
          <path d="M32 62 C20 58, 22 36, 16 32" stroke={tone.stroke} strokeWidth="3" strokeLinecap="round" fill="none" />
          <path d="M65 42 C76 42, 76 62, 67 64" stroke={tone.stroke} strokeWidth="3" strokeLinecap="round" fill="none" />
          <circle cx="49" cy="29" r="4" fill={accentHex} />
        </g>
      )}

      {motif === "watch" && (
        <g>
          <rect x="42" y="14" width="16" height="72" rx="3" fill={tone.fill} stroke={tone.stroke} strokeWidth="2" />
          <circle cx="50" cy="50" r="20" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="3" />
          <line x1="50" y1="50" x2="50" y2="37" stroke={tone.stroke} strokeWidth="2.4" strokeLinecap="round" />
          <line x1="50" y1="50" x2="60" y2="53" stroke={accentHex} strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="50" cy="50" r="2.2" fill={tone.stroke} />
        </g>
      )}

      {motif === "ring" && (
        <g>
          <circle cx="50" cy="50" r="24" stroke={tone.stroke} strokeWidth="9" fill="none" />
          <circle cx="50" cy="50" r="24" stroke={tone.fill} strokeWidth="5" fill="none" />
          <circle cx="50" cy="26" r="3" fill={accentHex} />
        </g>
      )}

      {(motif === "cylinder" ||
        motif === "grid" ||
        motif === "tray" ||
        motif === "mat" ||
        motif === "stand" ||
        motif === "plug" ||
        motif === "battery" ||
        motif === "scale" ||
        motif === "strap") && (
        <g>
          <rect x="24" y="26" width="52" height="48" rx="8" fill={tone.fill} stroke={tone.stroke} strokeWidth="2.5" />
          <rect x="33" y="35" width="34" height="16" rx="3" fill="#FDFCF9" stroke={tone.stroke} strokeWidth="1.6" />
          <circle cx="40" cy="62" r="4" fill={accentHex} />
          <line x1="50" y1="62" x2="66" y2="62" stroke={tone.stroke} strokeWidth="2.5" strokeLinecap="round" />
        </g>
      )}
    </svg>
  );
};
