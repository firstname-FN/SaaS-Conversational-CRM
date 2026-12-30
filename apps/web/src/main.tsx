import { StrictMode, useEffect, useLayoutEffect, useEffectEvent, useRef, useState } from "react";
import { OfflineLock, useWorkspaceApp } from "./Pwa";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bell,
  Building2,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Clock3,
  Eye,
  Globe2,
  LayoutDashboard,
  ContactRound,
  Code2,
  Building,
  BookUser,
  SlidersHorizontal,
  LockKeyhole,
  LogOut,
  Monitor,
  Palette,
  Pipette,
  PanelLeft,
  Pencil,
  RefreshCw,
  Search,
  ShieldCheck,
  Smartphone,
  X,
  Users,
} from "lucide-react";
import { Dashboard, Team, Passkeys, type Access } from "./Access";
import { Contacts, Controls } from "./Product";
import { Console, Executive } from "./Console";
import { Enquiries, type QueueFilter } from "./Enquiries";
import "./style.css";
import { Desk } from "./Desk";

const palettes = { ocean: "Ocean blue", grove: "Grove green", iris: "Iris purple", slate: "Slate gray" };
const zones = ["Asia/Kolkata", "UTC", "Europe/London", "America/New_York"];
type Preset = keyof typeof palettes;
type Accent = Preset | `#${string}`;
const presetHex: Record<Preset, `#${string}`> = {
  ocean: "#1062D5", grove: "#06745E", iris: "#6842C6", slate: "#40506B",
};
const isHex = (color: string): color is `#${string}` => /^#[0-9A-Fa-f]{6}$/.test(color);
const isPreset = (color: string): color is Preset => Object.hasOwn(palettes, color);
const colorName = (color: Accent) => isPreset(color) ? palettes[color] : color;

// Keep the exact brand color on the avatar. Use a darker shade when needed
// for white button labels and for text on light, tinted surfaces.
function brandTheme(color: Accent): React.CSSProperties | undefined {
  if (!isHex(color)) return;
  const channels = [1, 3, 5].map((start) => parseInt(color.slice(start, start + 2), 16));
  function luminance(rgb: number[]) {
    return rgb.reduce((sum, byte, i) => {
      const v = byte / 255;
      const linear = v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
      return sum + linear * [0.2126, 0.7152, 0.0722][i]!;
    }, 0);
  }
  let ink = channels;
  while (luminance(ink) > 0.13) ink = ink.map((v) => Math.floor(v * 0.95));
  return {
    "--brand": color,
    "--brand-text": luminance(channels) > 0.18 ? "black" : "white",
    "--accent": `rgb(${ink.join(", ")})`,
  } as React.CSSProperties;
}
type Profile = { name: string; zone: string; accent: Accent; version: number };
type Workspace = Profile &
  Access & {
    events: { event: string; happened_at: string }[];
  };
const empty: Profile = { name: "", zone: "Asia/Kolkata", accent: "ocean", version: 0 };
const navigation = {
  overview: { title: "Overview", Icon: LayoutDashboard },
  contacts: { title: "Contacts", Icon: BookUser },
  enquiries: { title: "Enquiries", Icon: ContactRound },
  profile: { title: "Workspace profile", Icon: Building2 },
  appearance: { title: "Appearance", Icon: Palette },
  branding: { title: "Agency branding", Icon: Building },
  developers: { title: "Developers", Icon: Code2 },
  controls: { title: "Workspace controls", Icon: SlidersHorizontal },
  security: { title: "Security & access", Icon: ShieldCheck },
  activity: { title: "Activity log", Icon: Activity },
  team: { title: "Team & invitations", Icon: Users },
};
type Page = keyof typeof navigation;
const pageKeys = Object.keys(navigation) as Page[];
const tasks = {
  name: {
    step: "Workspace name",
    title: "Name your workspace",
    detail: "Choose a name your team will recognize.",
    Icon: Building2,
  },
  zone: {
    step: "Time zone",
    title: "Set your time zone",
    detail: "Use local time for activity and reports.",
    Icon: Globe2,
  },
  accent: {
    step: "Brand color",
    title: "Choose a brand color",
    detail: "Personalize the look of your workspace.",
    Icon: Palette,
  },
};
type Task = keyof typeof tasks;
const steps = Object.keys(tasks) as Task[];
const events: Record<string, string> = {
  "enquiry.created": "Enquiry recorded",
  "enquiry.qualified": "Enquiry qualified",
  "enquiry.closed": "Enquiry closed",
  "workspace.created": "Workspace created",
  "team.invited": "Invitation created",
  "team.cancelled": "Invitation cancelled",
  "team.joined": "Member joined",
  "team.role_changed": "Member role changed",
  "team.removed": "Member removed",
  "session.revoked": "Session revoked",
  "passkey.added": "Passkey added",
  "passkey.removed": "Passkey removed",
  "export.requested": "Contact export prepared",
  "export.collected": "Contact export collected",
  "export.cancelled": "Contact export cancelled",
  "session.started": "Signed in",
  "session.ended": "Signed out",
  "profile.updated": "Workspace settings changed",
};
const actions = {
  name: tasks.name.step,
  zone: tasks.zone.step,
  accent: tasks.accent.step,
  identity: "Identity verification",
  search: "Search settings",
  help: "Help",
  preview: "Workspace preview",
  apply: "Apply settings",
  reset: "Reset draft",
  details: "Workspace details",
};
type Action = keyof typeof actions;

// Match the API's Unicode whitespace trim, including non-ASCII spaces.
function trimName(value: string) {
  return value.replace(/^\p{White_Space}+|\p{White_Space}+$/gu, "");
}
function nameError(value: string) {
  const trimmed = trimName(value);
  if (!trimmed) return "Enter a workspace name, not just spaces.";
  if (Array.from(trimmed).length > 60) return "Shorten the name to 60 characters or fewer.";
  if (/\p{C}/u.test(trimmed))
    return "Remove unsupported characters, such as invisible joiners in combined emoji.";
  return "";
}

function Mark() {
  return (
    <svg className="mark" viewBox="0 0 36 36" aria-hidden="true">
      <rect width="36" height="36" rx="11" fill="currentColor" />
      <path
        d="M6 17q6-14 12 0t12-1M6 24q6-14 12 0t12-1"
        fill="none"
        stroke="white"
        strokeWidth="2.8"
        strokeLinecap="round"
      />
    </svg>
  );
}
function Landscape() {
  return (
    <svg className="land" viewBox="0 0 1060 282" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
      <defs>
        <linearGradient id="sky" x2=".94" y2=".18">
          <stop stopColor="#edf6ff" />
          <stop offset=".6" stopColor="#d2e8ff" />
          <stop offset="1" stopColor="#95c6ff" />
        </linearGradient>
        <linearGradient id="veil">
          <stop stopColor="#eaf4ff" />
          <stop offset=".33" stopColor="#eaf4ff" stopOpacity=".96" />
          <stop offset=".72" stopColor="#eaf4ff" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="peak" x2=".3" y2="1">
          <stop stopColor="#448dee" />
          <stop offset="1" stopColor="#0a4fae" />
        </linearGradient>
        <linearGradient id="wing" x2=".8" y2=".4">
          <stop stopColor="#fff" />
          <stop offset="1" stopColor="#f2f8ff" />
        </linearGradient>
        <filter id="shadow" x="-40%" y="-50%" width="180%" height="230%">
          <feDropShadow dx="3" dy="13" stdDeviation="10" floodColor="#005dbd" floodOpacity=".25" />
        </filter>
      </defs>
      <path fill="url(#sky)" d="M0 0h1060v282H0z" />
      <circle cx="885" cy="118" r="95" fill="#fff" opacity=".22" />
      <circle cx="885" cy="118" r="72" fill="#fff" opacity=".49" />
      <path
        fill="#f8fbff"
        opacity=".74"
        d="M480 104q10-14 30-10q25-47 64-5q21-3 34 15zM937 66q9-12 22-11q19-33 50 0q19 0 25 11zM695 42q14-22 35-7q15-2 20 7z"
      />
      <path fill="#9ccaff" d="M274 282L529 164l64 16 84-53 88 37 108-17 70 13 117-49v171Z" />
      <path fill="#71adf7" d="M300 282l247-76 76-26 58 17 63-21 53 9 89-41 48 29 126-20v129Z" />
      <path fill="#4d92ed" d="M380 282l206-68 83 22 136-45 80 17 113-49 62 21v102Z" />
      <path fill="url(#peak)" d="M472 282l109-22 72-20 95 19 77-39 70-5 100-28 65-34v129Z" />
      <path fill="#124b9e" d="M708 282l117-20 38-14 56-8 141-42v84Z" />
      <g fill="#103f84">
        {Array.from({ length: 47 }, (_, i) => {
          const h = 12 + ((i * 23) % 33) * (i / 47 + 0.2);
          return (
            <path
              key={i}
              transform={`translate(${825 + i * 5} ${268 - i * 1.4}) scale(${h / 42})`}
              d="M0-42l-6 16h3l-6 12h4L-12 0h24L5-14h4L3-26h3Z"
            />
          );
        })}
      </g>
      <path fill="#103f84" d="M747 282l313-86v86Z" />
      <path fill="url(#veil)" d="M0 0h1060v282H0z" />
      <path
        d="M420 214C593 252 678 90 608 143S693 231 797 112"
        stroke="#2373dd"
        opacity=".85"
        strokeWidth="2.5"
        strokeDasharray="6 9"
        strokeLinecap="round"
        fill="none"
      />
      <g filter="url(#shadow)" transform="translate(725 43) rotate(-6 100 60)">
        <path d="M0 45L212 4L63 83Z" fill="#fff" />
        <path d="M63 83L212 4L88 131Z" fill="#4d92ed" />
        <path d="M86 93l2 38 29-25Z" fill="#1555b3" />
        <path d="M86 93L212 4l-50 134Z" fill="url(#wing)" />
        <path d="M86 93l2 38-25-48L212 4Z" fill="#85baff" />
      </g>
    </svg>
  );
}

function Modal({ title, close, children }: { title: string; close: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const node = ref.current;
    if (!node) return;
    node.showModal();
    node.querySelector<HTMLElement>("[data-initial-focus]")?.focus();
    return () => {
      node.close();
      // A drawer trigger can be hidden or removed before the native dialog closes.
      queueMicrotask(() => {
        if (document.activeElement === document.body && !document.querySelector("dialog[open]")) {
          document.querySelector<HTMLButtonElement>('[aria-controls="navigation"]')?.focus();
        }
      });
    };
  }, []);
  return (
    <dialog ref={ref} aria-labelledby="dialogtitle" onCancel={close}>
      <header>
        <h2 id="dialogtitle">{title}</h2>
        <button className="icon" aria-label="Close" onClick={close}>
          <X />
        </button>
      </header>
      {children}
    </dialog>
  );
}

function SettingsSearch({ pages, go }: { pages: Page[]; go: (page: Page) => void }) {
  const [search, setSearch] = useState("");
  const matches = pages.filter((page) => navigation[page].title.toLowerCase().includes(search.trim().toLowerCase()));

  // Keep native button semantics and Tab order. Never retain an index into
  // a previous workspace's destinations when the allowed pages change.
  function move(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.nativeEvent.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("input, button"));
    const index = controls.findIndex((control) => control === document.activeElement);
    if (index < 0 || controls.length === 1) return;
    event.preventDefault();
    const step = event.key === "ArrowDown" ? 1 : -1;
    controls[(index + step + controls.length) % controls.length]?.focus();
  }

  return (
    <div onKeyDown={move}>
      <input
        data-initial-focus
        aria-label="Search settings"
        aria-describedby="search-help"
        placeholder="Search settings…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <small id="search-help" className="hint">Use the arrow keys or Tab to move, then Enter to open.</small>
      <small role="status">
        {matches.length ? `${matches.length} ${matches.length === 1 ? "result" : "results"}` : "No matching settings."}
      </small>
      {matches.map((page) => (
        <button key={page} className="result" onClick={() => go(page)}>
          {navigation[page].title}
          <ChevronRight />
        </button>
      ))}
    </div>
  );
}

const narrowScreen = "(max-width: 860px)";
function useNavigation() {
  const [menu, setMenu] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [narrow, setNarrow] = useState(() => matchMedia(narrowScreen).matches);
  const toggle = useRef<HTMLButtonElement>(null);
  const drawer = useRef<HTMLElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    const breakpoint = matchMedia(narrowScreen);
    // The browser can blur a hidden rail button before dispatching the media change.
    let railFocused = false;
    const rememberFocus = (event: FocusEvent) => {
      railFocused = drawer.current?.contains(event.target as Node) ?? false;
    };
    const update = () => {
      if (breakpoint.matches && railFocused) toggle.current?.focus();
      setNarrow(breakpoint.matches);
      setMenu(false);
    };
    document.addEventListener("focusin", rememberFocus);
    breakpoint.addEventListener("change", update);
    return () => {
      document.removeEventListener("focusin", rememberFocus);
      breakpoint.removeEventListener("change", update);
    };
  }, []);
  useLayoutEffect(() => {
    if (menu) drawer.current?.querySelector("button")?.focus();
    else if (wasOpen.current && !document.querySelector("dialog[open]")) toggle.current?.focus();
    wasOpen.current = menu;
  }, [menu]);
  function cycleDrawer(event: React.KeyboardEvent<HTMLElement>) {
    if (!menu || event.key !== "Tab") return;
    const buttons = event.currentTarget.querySelectorAll<HTMLButtonElement>("button:enabled");
    const first = buttons.item(0),
      last = buttons.item(buttons.length - 1);
    if (event.target === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }
  function toggleNavigation() {
    if (narrow) setMenu(!menu);
    else setCollapsed(!collapsed);
  }
  return { menu, setMenu, collapsed, narrow, toggle, drawer, cycleDrawer, toggleNavigation };
}

const swatches: [Accent, string][] = [
  ["ocean", palettes.ocean],
  ["#4F46E5", "Indigo"],
  ["iris", palettes.iris],
  ["#AD37C4", "Orchid"],
  ["#DB2777", "Pink"],
  ["#DC3545", "Red"],
  ["#EA580C", "Orange"],
  ["#F59E0B", "Amber"],
  ["#84A827", "Lime"],
  ["#159455", "Emerald"],
  ["grove", palettes.grove],
  ["#0891B2", "Cyan"],
  ["#0284C7", "Sky"],
  ["slate", palettes.slate],
  ["#6D5146", "Cocoa"],
  ["#151C2D", "Midnight"],
];

function hexFor(value: string) {
  if (isPreset(value)) return presetHex[value];
  const upper = value.toUpperCase();
  return isHex(upper) ? upper : null;
}

function fromHex(hex: string) {
  const channel = (i: number) => parseInt(hex.slice(i, i + 2), 16) / 255;
  const r = channel(1),
    g = channel(3),
    b = channel(5);
  const v = Math.max(r, g, b),
    delta = v - Math.min(r, g, b);
  const h = !delta ? 0 : v === r ? (g - b) / delta : v === g ? 2 + (b - r) / delta : 4 + (r - g) / delta;
  return { h: (h * 60 + 360) % 360, s: v ? delta / v : 0, v };
}

// Hue is in degrees; saturation and brightness are unit fractions.
function toHex({ h, s, v }: ReturnType<typeof fromHex>) {
  return (
    "#" +
    [5, 3, 1]
      .map((n) => {
        const k = (n + h / 60) % 6;
        const c = v - v * s * Math.max(0, Math.min(k, 4 - k, 1));
        return Math.round(c * 255)
          .toString(16)
          .padStart(2, "0");
      })
      .join("")
      .toUpperCase()
  );
}

function ColorStudio({ value, change, id }: { value: string; change: (value: string) => void; id: string }) {
  const [picker, setPicker] = useState(false);
  const hex = hexFor(value);
  const [hsv, setHsv] = useState(() => fromHex(hex ?? presetHex.ocean));
  // Retain the chosen hue even when saturation or brightness reaches zero.
  function update(next: typeof hsv) {
    setHsv(next);
    change(toHex(next));
  }
  function select(text: string) {
    const next = hexFor(text);
    if (next) setHsv(fromHex(next));
    change(text);
  }
  function point(e: React.PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const bound = (n: number) => Math.min(1, Math.max(0, n));
    update({
      ...hsv,
      s: bound((e.clientX - box.left) / box.width),
      v: 1 - bound((e.clientY - box.top) / box.height),
    });
  }
  return (
    <div className="studio">
      <div className="studio-modes" role="group" aria-label="Color selection method">
        <button type="button" aria-pressed={!picker} onClick={() => setPicker(false)}>
          <Palette />
          Palette
        </button>
        <button type="button" aria-pressed={picker} onClick={() => setPicker(true)}>
          <Pipette />
          Color picker
        </button>
      </div>
      {picker ? (
        <div className="picker">
          <div
            className="spectrum"
            style={{ backgroundColor: `hsl(${hsv.h} 100% 50%)` }}
            onPointerDown={(e) => {
              e.currentTarget.setPointerCapture(e.pointerId);
              point(e);
            }}
            onPointerMove={(e) => {
              if (e.currentTarget.hasPointerCapture(e.pointerId)) point(e);
            }}
            aria-hidden="true"
          >
            <i style={{ left: `${hsv.s * 100}%`, top: `${(1 - hsv.v) * 100}%`, background: toHex(hsv) }} />
          </div>
          <label>
            Hue
            <input
              aria-label="Hue"
              type="range"
              max="360"
              value={Math.round(hsv.h)}
              onChange={(e) => update({ ...hsv, h: e.target.valueAsNumber })}
            />
          </label>
          <div className="picker-axes">
            <label>
              Saturation
              <input
                type="range"
                value={Math.round(hsv.s * 100)}
                onChange={(e) => update({ ...hsv, s: e.target.valueAsNumber / 100 })}
              />
            </label>
            <label>
              Brightness
              <input
                type="range"
                value={Math.round(hsv.v * 100)}
                onChange={(e) => update({ ...hsv, v: e.target.valueAsNumber / 100 })}
              />
            </label>
          </div>
        </div>
      ) : (
        <div className="swatch-grid" role="group" aria-label="Brand palette">
          {swatches.map(([accent, label]) => {
            const code = hexFor(accent)!;
            return (
              <button
                key={accent}
                type="button"
                aria-label={label}
                title={`${label} · ${code}`}
                aria-pressed={code === hex}
                onClick={() => select(accent)}
                style={{ backgroundColor: code }}
              >
                {code === hex && <Check />}
              </button>
            );
          })}
        </div>
      )}
      <div className="hex-row">
        <input
          type="color"
          aria-label="Pick a custom color"
          title="Open device color picker"
          value={hex ?? toHex(hsv)}
          onChange={(e) => select(e.target.value.toUpperCase())}
        />
        <input
          aria-label="Custom hex color"
          spellCheck={false}
          autoComplete="off"
          placeholder="#1062D5"
          aria-invalid={!hex}
          aria-describedby={id}
          value={isPreset(value) ? presetHex[value] : value}
          onChange={(e) => {
            const text = e.target.value.trim();
            select(!text || text.startsWith("#") ? text : `#${text}`);
          }}
        />
        <span>HEX</span>
      </div>
      <small className="hint" role="status" id={id}>
        {hex
          ? "Text and buttons may use a darker shade for contrast."
          : "Enter six hex digits, for example #E85D04."}
      </small>
    </div>
  );
}

function Hills() {
  return (
    <svg className="hills" viewBox="0 0 560 190" preserveAspectRatio="xMaxYMax meet" aria-hidden="true">
      <defs>
        <linearGradient id="horizon" x2="0" y2="1">
          <stop stopColor="#97d2f6" />
          <stop offset="1" stopColor="#fff5ce" />
        </linearGradient>
        <linearGradient id="fog">
          <stop stopColor="white" stopOpacity="0" />
          <stop offset=".47" stopColor="white" />
        </linearGradient>
        <mask id="fade">
          <rect width="560" height="190" fill="url(#fog)" />
        </mask>
        <path id="fir" d="M0 0l-8 22h4l-9 16h7l-11 18h15v8h4v-8h15L6 38h7L4 22h4Z" />
      </defs>
      <g mask="url(#fade)">
        <rect width="560" height="190" fill="url(#horizon)" />
        <circle cx="395" cy="72" r="45" fill="#fff3c2" />
        <circle cx="395" cy="72" r="52" fill="#ffedab" opacity=".23" />
        <path
          fill="white"
          opacity=".8"
          d="M139 63q6-13 23-10q5-27 38-18q15 3 18 19q20-8 31 9ZM423 58q6-11 24-10q6-21 25-13q9 2 12 12q17-3 24 11Z"
        />
        <path fill="#92bed9" d="M50 150L230 77l37 13 43-27 88 56L510 67l50 19v104H50Z" />
        <path
          fill="#fff"
          opacity=".78"
          d="M270 88l40-25 42 27-31-10-5 6-11-8-15 10-4-4ZM471 85l39-18 28 10-26-3-13 8-4-4Z"
        />
        <path fill="#588dbc" d="M100 172Q199 105 288 118T560 90V190H100Z" />
        <path fill="#297b86" d="M220 182Q347 128 560 99v91H220Z" />
        <path fill="#5eafa3" d="M60 160Q180 90 340 144T560 157v33H60Z" />
        <g fill="#165968">
          {[246, 265, 289, 432, 446, 462, 479, 501, 519, 542, 558].map((x, i) => (
            <use
              key={x}
              href="#fir"
              transform={`translate(${x} ${x < 350 ? 96 : 73}) scale(${0.48 + ((i * 7) % 5) * 0.09})`}
            />
          ))}
        </g>
        <path fill="#98c984" d="M68 190Q342 91 560 147v43Z" />
        <path fill="#fbe2a8" d="M355 133q-51 14-10 23t-58 34h72q56-29 7-36t-6-21Z" />
        <g transform="translate(310 81)">
          <path fill="#fff7dc" d="M0 26 27 0l28 26v31H0Z" />
          <path fill="#ffc887" d="M55 26h47v31H55Z" />
          <path fill="#945e4b" d="M78 1V-9h10v25Z" />
          <path fill="#e06839" d="M27 0h54l28 29H55Z" />
          <path stroke="#753f36" strokeWidth="5" fill="none" d="M-5 31 27 0l30 30" />
          <path fill="#254767" d="M21 57V35h12v22ZM66 36h10v11H66ZM84 36h10v11H84Z" />
          <circle cx="27" cy="21" r="5" fill="#254767" />
        </g>
        <path fill="#368a78" d="M0 169Q175 123 312 190H0ZM348 190q132-71 212-51v51Z" />
        <g fill="#144f58">
          {[108, 140, 167, 191, 212, 448, 472, 503, 538, 560].map((x, i) => (
            <use
              key={x}
              href="#fir"
              transform={`translate(${x} 193) scale(${0.65 + ((i * 5) % 7) * 0.18}) translate(0 -62)`}
            />
          ))}
        </g>
        <path
          d="M245 38q8-2 13 5 3-8 12-9m9-12q5 0 8 4 3-5 9-5"
          stroke="#39617d"
          strokeWidth="2"
          fill="none"
        />
      </g>
    </svg>
  );
}
function DraftSetup({
  profile,
  ready,
  finish,
  open,
}: {
  profile: Profile;
  ready: boolean;
  finish: (draft: Profile) => void;
  open: (action: Action) => void;
}) {
  // Changes stay separate from the approved draft until Finish setup.
  const [draft, setDraft] = useState(profile);
  const [color, setColor] = useState<string>(profile.accent);
  const [editing, setEditing] = useState(!ready);
  const [phone, setPhone] = useState(false);
  const [touched, setTouched] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const label = trimName(draft.name);
  const error = nameError(draft.name);
  const code = hexFor(color);
  const accent = isPreset(color) ? color : code;
  const initials = label
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => Array.from(part)[0])
    .join("")
    .toUpperCase();
  const invalid = !!error || !code;
  function review() {
    setEditing(false);
    requestAnimationFrame(() => document.getElementById("draft-ready")?.focus());
  }
  function finishDraft() {
    if (error || !accent) return;
    finish({ ...draft, name: label, accent });
    review();
  }
  return (
    <div className="setup-grid" style={brandTheme(code ?? presetHex.ocean)}>
      <section className="setup-form card">
        {editing ? (
          <div role="group" aria-label="Workspace setup">
            <div className="basics">
              <label>
                Workspace name
                <input
                  ref={input}
                  placeholder="e.g. Oak Studio"
                  autoComplete="off"
                  value={draft.name}
                  aria-invalid={!!error && touched}
                  aria-describedby="name-help"
                  onBlur={() => setTouched(true)}
                  onChange={(e) => {
                    setTouched(true);
                    setDraft({ ...draft, name: e.target.value });
                  }}
                />
              </label>
              <label>
                Time zone
                <select value={draft.zone} onChange={(e) => setDraft({ ...draft, zone: e.target.value })}>
                  {zones.map((zone) => (
                    <option key={zone}>{zone}</option>
                  ))}
                </select>
              </label>
            </div>
            <small id="name-help" role="status">
              {touched && error}
            </small>
            <h2>Brand color</h2>
            <ColorStudio id="draft-color-help" value={color} change={setColor} />
            <button type="button" className="primary finish" disabled={invalid} onClick={finishDraft}>
              Finish setup <ArrowRight />
            </button>
            {ready && (
              <button
                type="button"
                className="access-link"
                onClick={() => {
                  setDraft(profile);
                  setColor(profile.accent);
                  review();
                }}
              >
                Cancel changes
              </button>
            )}
          </div>
        ) : (
          <div className="setup-summary">
            <span className="count" role="status">
              <Check /> {steps.length} of {steps.length} complete
            </span>
            <h2 tabIndex={-1} id="draft-ready">
              Your draft is ready
            </h2>
            <p>Explore settings now. Private workspace data stays locked until you verify your identity.</p>
            <dl>
              {steps.map((key) => (
                <div key={key}>
                  <dt>{tasks[key].step}</dt>
                  <dd>{key === "accent" ? colorName(profile.accent) : profile[key]}</dd>
                </div>
              ))}
            </dl>
            <button className="primary finish" onClick={() => open("search")}>
              Continue to settings <ArrowRight />
            </button>
            <div className="summary-actions">
              <button
                onClick={() => {
                  setEditing(true);
                  requestAnimationFrame(() => input.current?.focus());
                }}
              >
                <Pencil /> Edit draft
              </button>
              <button onClick={() => open("reset")}>Reset draft</button>
            </div>
          </div>
        )}
      </section>
      <section className="setup-preview card">
        <div className="line">
          <h2>Live preview</h2>
          <div className="devices" role="group" aria-label="Preview layout">
            <button aria-label="Desktop preview" aria-pressed={!phone} onClick={() => setPhone(false)}>
              <Monitor />
            </button>
            <button aria-label="Mobile preview" aria-pressed={phone} onClick={() => setPhone(true)}>
              <Smartphone />
            </button>
          </div>
        </div>
        <div className="stage">
          <div className={`mock ${phone ? "phone" : ""}`}>
            <div className="mock-title">
              <span className="avatar">{initials && !error ? initials : <Building2 />}</span>
              <div>
                <strong>{!error ? label : "Your workspace"}</strong>
                <small>{draft.zone}</small>
              </div>
            </div>
            <div className="mock-body" aria-hidden="true">
              <div className="mock-nav">
                <LayoutDashboard />
                <Users />
                <Activity />
                <SlidersHorizontal />
              </div>
              <div className="mock-main">
                <b />
                <div>
                  <i />
                  <i />
                  <i />
                </div>
                <svg viewBox="0 0 200 80">
                  <path
                    fill="currentColor"
                    opacity=".12"
                    d="M0 61Q20 62 39 44T80 39T120 27T162 25T200 7V80H0Z"
                  />
                  <path
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                    d="M0 61Q20 62 39 44T80 39T120 27T162 25T200 7"
                  />
                </svg>
                <b />
                <b />
              </div>
            </div>
          </div>
        </div>
        <div className="sample-code">
          <i />
          {code ?? "Invalid color"}
        </div>
        {!editing && (
          <button className="secondary" onClick={() => open("preview")}>
            <Eye />
            Open preview
          </button>
        )}
        <button className="access-link" onClick={() => open("identity")}>
          <ShieldCheck />
          Check verification status
        </button>
      </section>
    </div>
  );
}

function App() {
  const pwa = useWorkspaceApp();
  const [profile, setProfile] = useState(empty),
    [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [activation, setActivation] = useState(false);
  const [configured, setConfigured] = useState(false);
  const manager = !!workspace && ["workspace_owner", "admin"].includes(workspace.capability);
  const pipeline = !!workspace?.pipeline;
  const pages = pageKeys.filter(
    (key) =>
      (manager || !["team", "contacts", "controls", "branding", "developers"].includes(key)) &&
      (pipeline || key !== "enquiries"),
  );
  const pin = pages.findIndex((p) => p === workspace?.desk?.pin);
  if (pin > 1) pages.splice(1, 0, ...pages.splice(pin, 1));
  const [filter, setFilter] = useState<QueueFilter>({});
  const [confirmed, setConfirmed] = useState<Task[]>([]),
    [selected, setPage] = useState<Page>("overview");
  const page = pages.includes(selected) ? selected : "overview";
  const [modal, setModal] = useState<Action | null>(null),
    [value, setValue] = useState("");
  const { menu, setMenu, collapsed, narrow, toggle, drawer, cycleDrawer, toggleNavigation } = useNavigation();
  const [mobile, setMobile] = useState(false);
  const [status, setStatus] = useState("Checking access…"),
    [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  // A cached launch can report online even when the first request cannot connect.
  const [checkingLaunch, setCheckingLaunch] = useState(() => Boolean(navigator.serviceWorker?.controller));
  const [offlineMode, setOfflineMode] = useState(!navigator.onLine);
  const generation = useRef(0),
    authenticated = useRef(false);
  const name = profile.name || "Workspace";
  const initials = profile.name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => Array.from(s)[0])
    .join("")
    .toUpperCase();
  const done = {
    name: !!profile.name,
    zone: confirmed.includes("zone"),
    accent: confirmed.includes("accent"),
  };
  const descriptions = { name, zone: profile.zone, accent: colorName(profile.accent) };
  const count = steps.filter((key) => done[key]).length;
  const draftReady = !workspace && count === steps.length;
  const onboarding = !workspace && page === "overview";
  const invalidColor = modal === "accent" && !hexFor(value);
  const invalidName = modal === "name" ? nameError(value) : "";
  const grace = workspace?.service_phase === "grace";
  const editable =
    !workspace || (!grace && workspace.fresh && workspace.capability === "workspace_owner");
  const dirty =
    !!workspace &&
    (profile.name !== workspace.name ||
      profile.accent !== workspace.accent ||
      profile.zone !== workspace.zone);
  function clearPrivate() {
    setActivation(false);
    if (authenticated.current) {
      setProfile(empty);
      setFilter({});
      setConfirmed([]);
      setPage("overview");
      setModal(null);
      setValue("");
      setNotice("");
      setWorkspace(null);
    }
    authenticated.current = false;
  }
  async function sync(afterWrite = false) {
    // Late mutation callbacks must not reopen private views after an offline event.
    if (document.hidden || !navigator.onLine) return;
    const id = ++generation.current;
    try {
      const response = await fetch("/api/workspace", { cache: "no-store", signal: AbortSignal.timeout(15000) });
      if (id !== generation.current) return;
      if (response.ok) {
        const current: Workspace = await response.json();
        if (id !== generation.current) return;
        if (
          !authenticated.current ||
          current.view_id !== workspace?.view_id ||
          current.version !== profile.version
        ) {
          setProfile({
            name: current.name,
            accent: current.accent,
            zone: current.zone,
            version: current.version,
          });
          setModal(null);
          setConfirmed(["zone", "accent"]);
        }
        if (current.view_id !== workspace?.view_id) {
          setPage("overview");
          setFilter({});
        }
        authenticated.current = true;
        setConfigured(true);
        setWorkspace(current);
        setCheckingLaunch(false);
        setOfflineMode(false);
        setStatus("Verified session");
        return;
      }
      clearPrivate();
      if (response.status !== 401) throw Error();
      const responseStatus = await fetch("/api/status", { cache: "no-store", signal: AbortSignal.timeout(15000) });
      if (!responseStatus.ok) throw Error();
      const info = await responseStatus.json();
      if (id !== generation.current) return;
      setCheckingLaunch(false);
      setOfflineMode(false);
      setActivation(info.activation === true && info.identity === "configured");
      setConfigured(info.identity === "configured");
      setStatus(
        info.identity === "configured"
          ? "Sign in through your trusted identity service."
          : "Identity service not connected. Private data stays locked.",
      );
    } catch {
      if (id === generation.current) {
        clearPrivate();
        setConfigured(false);
        // Preserve the existing readback receipt for an interrupted online save.
        setOfflineMode(checkingLaunch || (offlineMode && Boolean(navigator.serviceWorker?.controller)));
        setCheckingLaunch(false);
        setStatus("Unable to verify access. Check your connection.");
        if (afterWrite) setNotice("Change received, but the workspace could not refresh. Reconnect and check before retrying.");
      }
    }
  }
  function open(i: Action) {
    setNotice("");
    setValue(i === "name" ? profile.name : i === "zone" ? profile.zone : profile.accent);
    setModal(i);
    setMenu(false);
  }
  function go(i: Page, selection: QueueFilter = {}) {
    setFilter(selection);
    setPage(i);
    setMenu(false);
    setModal(null);
    setNotice("");
    // The prefilled form and restored contact have their own focus targets.
    if (!selection.newFor && !(i === "contacts" && selection.directory)) {
      requestAnimationFrame(() => heading.current?.focus({ preventScroll: true }));
    }
    window.scrollTo(0, 0);
  }
  const heading = useRef<HTMLHeadingElement>(null);
  const main = useRef<HTMLElement>(null);
  const wasOffline = useRef(false);
  useLayoutEffect(() => {
    if (checkingLaunch) return;
    if (wasOffline.current && !offlineMode) main.current?.focus();
    wasOffline.current = offlineMode;
  }, [offlineMode, checkingLaunch]);
  const reconnect = useEffectEvent(() => {
    if (navigator.onLine) void sync();
  });
  const shortcut = useEffectEvent(() => {
    if (modal === "search") {
      document.querySelector<HTMLInputElement>("dialog[open] input")?.focus();
      return;
    }
    if (modal || offlineMode || checkingLaunch) return;
    if (document.activeElement === document.body)
      document.querySelector<HTMLButtonElement>(".search")?.focus();
    open("search");
  });
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (e.defaultPrevented || e.isComposing) return;
      if (!e.altKey && !e.shiftKey && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        shortcut();
      }
      if (e.key === "Escape") setMenu(false);
    }
    function offline() {
      setMenu(false);
      setModal(null);
      setCheckingLaunch(false);
      setOfflineMode(true);
      generation.current++;
      clearPrivate();
      setConfigured(false);
      setStatus("Offline. Reconnect to verify access.");
    }
    function visibility() {
      if (document.hidden) {
        generation.current++;
        clearPrivate();
      } else reconnect();
    }
    if (navigator.onLine) reconnect();
    else offline();
    window.addEventListener("online", reconnect);
    window.addEventListener("keydown", keys);
    window.addEventListener("offline", offline);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      generation.current++;
      window.removeEventListener("keydown", keys);
      window.removeEventListener("online", reconnect);
      window.removeEventListener("offline", offline);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, []);
  useEffect(() => {
    if (!workspace) return;
    const timer = setTimeout(reconnect, 60000);
    return () => clearTimeout(timer);
  }, [workspace]);
  function choose(accent: Accent) {
    setProfile({ ...profile, accent });
    setConfirmed((prev) => (prev.includes("accent") ? prev : [...prev, "accent"]));
  }
  function confirm() {
    if (!editable || invalidName || invalidColor || !(modal === "name" || modal === "zone" || modal === "accent")) return;
    if (modal === "name") setProfile({ ...profile, name: trimName(value) });
    if (modal === "zone") setProfile({ ...profile, zone: value });
    if (modal === "accent") {
      const color = isPreset(value) ? value : value.toUpperCase();
      if (!isPreset(color) && !isHex(color)) return;
      choose(color);
    }
    if (modal === "zone") setConfirmed((prev) => (prev.includes("zone") ? prev : [...prev, "zone"]));
    setModal(null);
  }
  async function submit(logout = false, switchWorkspace = false) {
    if (!logout && !editable) return;
    generation.current++;
    setBusy(true);
    setNotice("");
    try {
      const r = await fetch(logout ? "/api/session" : "/api/workspace", {
        method: logout ? "DELETE" : "PUT",
        ...(switchWorkspace ? { signal: AbortSignal.timeout(12000), redirect: "error" as const } : {}),
        headers: {
          "Content-Type": "application/json",
          "X-Omni-Request": "1",
          "X-Omni-Context": workspace?.view_id ?? "",
        },
        body: JSON.stringify(logout ? {} : profile),
      });
      setModal(null);
      if (r.status === 401 || logout) clearPrivate();
      if (!r.ok) {
        setNotice(
          r.status === 409
            ? "Settings changed elsewhere. Refresh before editing."
            : r.status === 403
              ? "Fresh verification is required."
              : "Could not confirm this action. Check access before retrying.",
        );
        return;
      }
      if (logout && switchWorkspace) {
        if (r.status !== 204 || document.hidden || !navigator.onLine) {
          setNotice("Check your session before switching workspaces.");
          return;
        }
        location.replace("/activate");
        return;
      }
      await sync();
      setNotice(logout ? "Signed out." : "Workspace updated.");
    } catch {
      if (logout) clearPrivate();
      setModal(null);
      setNotice("Outcome unknown. Refresh before trying again.");
    } finally {
      setBusy(false);
    }
  }
  if (offlineMode) return <OfflineLock retry={() => sync()} />;
  if (checkingLaunch) return <main className="offline-lock"><p role="status">Checking access…</p></main>;
  const colors = (selected: string, onChange: (c: Accent) => void) => (
    <div className="colors" role="group" aria-label="Brand color">
      {(Object.keys(palettes) as Preset[]).map((c) => (
        <button
          key={c}
          disabled={!editable}
          aria-label={palettes[c]}
          title={palettes[c]}
          aria-pressed={c === selected}
          onClick={() => onChange(c)}
          className={c}
        >
          <span>{selected === c && <Check size={17} />}</span>
        </button>
      ))}
    </div>
  );
  const avatar = <div className="avatar">{initials || <Building2 size={22} />}</div>;
  const preview = (
    <div className="mini">
      <div className="minibar">
        <i />
        <i />
        <i />
      </div>
      <div className="minibody">
        <div className="minirail">
          <b />
          <b />
          <b />
          <b />
        </div>
        <div className="minimain">
          <div className="identity">
            {avatar}
            <div>
              <strong>{name}</strong>
              <small>{profile.zone}</small>
            </div>
          </div>
          <div className="blocks">
            <i />
            <i />
            <i />
          </div>
        </div>
      </div>
    </div>
  );
  const security = (
    <>
      <div className="callout">
        <ShieldCheck />
        <div>
          <strong>{workspace ? "Verified with MFA" : "Identity verification required"}</strong>
          <p role="status">{status}</p>
        </div>
      </div>
      <p>
        Sign in with a registered passkey or use your authenticator app at the trusted sign-in service. Never share codes in a support ticket. This preview cannot enroll an authenticator or send email codes.
        Support access and automatic recovery are disabled.
      </p>
      <button className="secondary" onClick={() => void sync()}>
        <RefreshCw />
        Check access
      </button>
      {activation && !workspace && (
        <button className="secondary" onClick={() => location.assign("/activate")}>
          <LockKeyhole /> Sign in or recover access
        </button>
      )}
      <Passkeys key={workspace?.view_id} workspace={workspace} enabled={configured} refresh={sync} />
    </>
  );
  return (
    <div
      className={`app ${isHex(profile.accent) ? "custom" : profile.accent} ${collapsed ? "compact" : ""} ${menu ? "show" : ""}`}
      style={brandTheme(profile.accent)}
    >
      {!menu && (
        <button className="skip-main" onClick={() => main.current?.focus()}>
          Skip to main content
        </button>
      )}
      {menu && (
        <button
          className="shade"
          aria-hidden="true"
          tabIndex={-1}
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <aside
        id="navigation"
        ref={drawer}
        role={menu ? "dialog" : undefined}
        aria-modal={menu || undefined}
        aria-label="Workspace navigation"
        onKeyDown={cycleDrawer}
      >
        <div className="brand">
          <Mark />
          <span>OmniFlow</span>
          <button className="icon mobile" aria-label="Close navigation" onClick={() => setMenu(false)}>
            <X />
          </button>
        </div>
        <button
          className="workspace"
          onClick={() => open("details")}
          aria-label={collapsed && !narrow ? "Workspace details" : undefined}
          title="Workspace details"
        >
          {avatar}
          <span>
            <strong>{name}</strong>
            <small>{workspace ? "Workspace" : "Local draft"}</small>
          </span>
          <ChevronDown />
        </button>
        <nav>
          {pages.map((i) => {
            const { title, Icon } = navigation[i];
            return (
              <div key={title}>
                {(i === "overview" || i === "security") && (
                  <small>{i === "overview" ? "Workspace" : "Administration"}</small>
                )}
                <button
                  aria-label={title}
                  title={title}
                  aria-current={i === page ? "page" : undefined}
                  onClick={() => go(i)}
                >
                  <Icon />
                  <span>{title}</span>
                </button>
              </div>
            );
          })}
        </nav>
        <div className="bottom">
          {pwa.button}
          <button onClick={() => open("help")} title="Help">
            <CircleHelp />
            <span>Help & guidance</span>
          </button>
          <button onClick={() => open("identity")} title="Access status">
            <LockKeyhole />
            <span>{workspace ? "Verified access" : "Private data locked"}</span>
          </button>
        </div>
      </aside>
      <div className="shell" inert={menu}>
        <header className="top">
          <button
            className="icon"
            ref={toggle}
            aria-controls="navigation"
            aria-expanded={narrow ? menu : !collapsed}
            aria-label="Toggle navigation"
            onClick={toggleNavigation}
          >
            <PanelLeft />
          </button>
          <i />
          <span>Workspace</span>
          <ChevronRight size={15} />
          <strong>{navigation[page].title}</strong>
          <button
            className="search"
            onClick={() => open("search")}
            aria-label="Search settings"
            aria-keyshortcuts="Control+k Meta+k"
          >
            <Search />
            <span>Search settings</span>
            <kbd>⌘ K</kbd>
          </button>
          <button className="icon" aria-label="Activity log" onClick={() => go("activity")}>
            <Bell />
          </button>
          <button className="user" onClick={() => open("details")} aria-label="Workspace details">
            {initials || "W"}
          </button>
        </header>
        <main
          ref={main}
          id="workspace-main"
          tabIndex={-1}
          className={onboarding ? "onboarding" : grace ? "renewal-grace" : undefined}
        >
          {onboarding && activation && (
            <section className="account-entry">
              <div>
                <strong>Access your CRM</strong>
                <p>Sign in, accept a business invitation or recover a lost device. Setup below is a local draft.</p>
              </div>
              <button className="primary" onClick={() => location.assign("/activate")}>
                Sign in or join <ArrowRight />
              </button>
              <button className="secondary" onClick={() => go("security")}>
                <LockKeyhole /> Use a passkey
              </button>
            </section>
          )}
          {pwa.notice && <p role="status" className="app-notice">{pwa.notice}</p>}
          {grace && (
            <div className="callout" role="status"><ShieldCheck/><div>
              <strong>Renewal overdue · Limited access</strong>
              <p>{manager
                ? "Until renewal, new enquiries, deal changes, invitations and exports are paused. You can still edit existing contacts and reduce access."
                : "Work is read-only until renewal. Contact the workspace owner about renewal."}</p>
            </div></div>
          )}
          {onboarding ? (
            <header className="setup-heading">
              <Hills />
              <div>
                <strong>OMNIFLOW / WORKSPACE SETUP</strong>
                <h1 ref={heading} tabIndex={-1}>Make it yours</h1>
                <p>Personalize your workspace and see your changes live.</p>
              </div>
            </header>
          ) : <div className="heading">
            <h1 ref={heading} tabIndex={-1}>
              {navigation[page].title}
            </h1>
            <button className="secondary" onClick={() => open("preview")}>
              <Eye />
              Preview<span className="wide"> workspace</span>
            </button>
          </div>}
          {notice && (
            <p className="notice" role="status">
              {notice}
            </p>
          )}
          {dirty && (
            <div className="notice">
              Unsaved changes{" "}
              <button disabled={!editable} onClick={() => open("apply")}>
                Review changes →
              </button>
            </div>
          )}
          {page === "overview" && workspace?.desk && (
            <Desk key={`desk-${workspace.view_id}`} workspace={workspace} name={workspace.name} refresh={sync}
              open={(reference) => go("enquiries", { reference })} go={go} />
          )}
          {page === "overview" && workspace && !workspace.desk && (
            <section className="hero verified">
              <Landscape />
              <div className="intro">
                <div className="flag"><span /> VERIFIED WORKSPACE</div>
                <h2>{name}</h2>
                <p>Manage your workspace preferences and review recent account activity.</p>
                <button className="primary" onClick={() => go("activity")}>
                  View activity
                  <ArrowRight />
                </button>
              </div>
            </section>
          )}
          {page === "overview" && workspace && (
            <Executive
              key={`sales-${workspace.view_id}`}
              workspace={workspace}
              open={(selection) => go("enquiries", selection)}
            />
          )}
          {manager && (page === "enquiries" || page === "contacts") && (
            <div className="switcher" role="group" aria-label="CRM views">
              <button aria-pressed={page === "contacts"} onClick={() => go("contacts")}>
                Contact list
              </button>
              <button aria-pressed={page === "enquiries"} onClick={() => go("enquiries")}>
                Enquiry pipeline
              </button>
            </div>
          )}
          {onboarding ? (
            <DraftSetup key={JSON.stringify([profile,draftReady])} profile={profile} ready={draftReady} open={open}
              finish={(draft) => { setProfile(draft); setConfirmed(["zone", "accent"]); }} />
          ) : (page === "developers" || page === "branding") && manager && workspace ? (
            <Console
              key={workspace.view_id + page}
              workspace={workspace}
              refresh={sync}
              branding={page === "branding"}
            />
          ) : page === "contacts" && manager && workspace ? (
            <Contacts
              key={workspace.view_id}
              workspace={workspace}
              refresh={sync}
              position={filter.directory}
              openPipeline={(directory, name) => go("enquiries", {
                reference: directory.reference, directory, ...(name ? { newFor: name } : {}),
              })}
            />
          ) : page === "controls" && manager && workspace ? (
            <Controls key={workspace.view_id} workspace={workspace} refresh={sync} />
          ) : page === "enquiries" && workspace ? (
            <Enquiries
              filter={filter}
              backToContact={() => filter.directory && go("contacts", { directory: filter.directory })}
              key={workspace.view_id + JSON.stringify(filter)}
              workspace={workspace}
              refresh={sync}
              zone={workspace.zone}
            />
          ) : (
            <div className="columns">
              <section className="card checklist">
                {page === "overview" && workspace && <Dashboard workspace={workspace} />}
                {page === "team" && manager && workspace && (
                  <Team key={workspace.view_id} workspace={workspace} refresh={sync} />
                )}
                {(page === "profile" || page === "appearance") && (
                    <>
                      <h2>{navigation[page].title}</h2>
                      {!editable && !grace && (
                        <p>View only. Editing requires owner rights and fresh verification.</p>
                      )}
                      {steps.map((key, i) => {
                        const { title, detail, Icon } = tasks[key];
                        if (
                          (page === "profile" && key !== "name" && key !== "zone") ||
                          (page === "appearance" && key !== "accent")
                        )
                          return null;
                        return (
                          <button
                            key={i}
                            className="task"
                            disabled={!editable}
                            onClick={() => open(key)}
                          >
                            <span className={"tile t" + i}>
                              <Icon />
                            </span>
                            <span>
                              <strong>{title}</strong>
                              <small>{done[key] ? descriptions[key] : detail}</small>
                            </span>
                            {done[key] ? <Check className="ok" /> : <ChevronRight className="chev" />}
                          </button>
                        );
                      })}
                      {page === "profile" && (
                        <button
                          className="secondary"
                          onClick={() => open(workspace ? "apply" : "reset")}
                          disabled={!editable || (!!workspace && !dirty)}
                        >
                          {workspace ? "Review changes" : "Reset draft"}
                        </button>
                      )}
                      {page === "appearance" && (
                        <>
                          <p>Choose a color to see it applied across the interface.</p>
                          {colors(profile.accent, choose)}
                        </>
                      )}
                    </>
                  )}
                {page === "security" && security}
                {page === "activity" &&
                  (!workspace ? (
                    security
                  ) : (
                    <>
                      <h2>Recent activity</h2>
                      <p>Up to 20 events visible to your role.</p>
                      {workspace.events.map((e, i) => (
                        <div className="task" key={i}>
                          <Clock3 />
                          <span>
                            {events[e.event] ?? e.event.replace(".", " · ")}
                            <small>
                              {new Date(e.happened_at).toLocaleString(undefined, {
                                timeZone: workspace.zone,
                                timeZoneName: "short",
                              })}
                            </small>
                          </span>
                        </div>
                      ))}
                    </>
                  ))}
              </section>
              <section className="card preview">
                <div className="line">
                  <h2>Workspace preview</h2>
                  <button
                    className="icon"
                    aria-label="Edit workspace name"
                    disabled={!editable}
                    onClick={() => open("name")}
                  >
                    <Pencil />
                  </button>
                </div>
                <button className="mat" aria-label="Open preview" onClick={() => open("preview")}>
                  {preview}
                </button>
                <div className="line">
                  <strong>Brand color</strong>
                  <small>{colorName(profile.accent)}</small>
                </div>
                {colors(profile.accent, choose)}
                <button className="secondary custom-color" disabled={!editable} onClick={() => open("accent")}>
                  {isHex(profile.accent) ? <span className="custom-chip" /> : <Palette />} Custom color
                </button>
                <button className="link" onClick={() => go(page === "appearance" ? "profile" : "appearance")}>
                  {page === "appearance" ? "Workspace profile" : "Customize appearance"}
                  <ArrowUpRight />
                </button>
              </section>
            </div>
          )}
          <div className="foot">
            <LockKeyhole />
            {workspace
              ? grace
                ? "Settings changes are paused until renewal."
                : "Settings changes require fresh verification."
              : "Draft settings stay in this tab. No workspace has been created."}
          </div>
        </main>
      </div>
      {modal !== null && (
        <Modal key={modal} title={actions[modal]} close={() => setModal(null)}>
          {(modal === "name" || modal === "zone" || modal === "accent") && (
            <>
              <p>{tasks[modal].detail}</p>
              {modal === "name" && (
                <input
                  aria-label="Workspace name"
                  placeholder="Workspace name"
                  aria-invalid={!!invalidName}
                  aria-describedby="name-help"
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                />
              )}
              {modal === "name" && (
                <small className="hint" id="name-help" role="status">
                  {invalidName || "Up to 60 characters. Outer spaces are trimmed."}
                </small>
              )}
              {modal === "zone" && (
                <select aria-label="Time zone" value={value} onChange={(e) => setValue(e.target.value)}>
                  {zones.map((zone) => (
                    <option key={zone}>{zone}</option>
                  ))}
                </select>
              )}
              {modal === "accent" && <ColorStudio id="hex-help" value={value} change={setValue} />}
              <button className="primary" disabled={!editable || !!invalidName || invalidColor} onClick={confirm}>
                Apply to draft
                <Check />
              </button>
            </>
          )}
          {modal === "identity" && (
            <>
              {security}
              {draftReady && (
                <button className="primary" onClick={() => open("search")}>
                  Continue to settings <ArrowRight />
                </button>
              )}
            </>
          )}
          {modal === "search" && <SettingsSearch pages={pages} go={go} />}
          {modal === "help" && (
            <>
              {pwa.guide}
              <p>
                Enter a workspace name, time zone and brand color, then finish setup. Open Preview to compare
                desktop and mobile layouts.
              </p>
              <p>
                Local drafts are cleared on reload. Workspace access requires a verified identity service.
                Never enter credentials here.
              </p>
              <button className="secondary" onClick={() => go("security")}>
                View security settings
              </button>
            </>
          )}
          {modal === "preview" && (
            <>
              <div className="switch">
                <button aria-pressed={!mobile} onClick={() => setMobile(false)}>
                  <Monitor />
                  Desktop
                </button>
                <button aria-pressed={mobile} onClick={() => setMobile(true)}>
                  <Smartphone />
                  Mobile
                </button>
              </div>
              <div className="mat full-preview">
                <div className={mobile ? "sample narrow" : "sample"}>
                  <div className="identity">
                    {avatar}
                    <div>
                      <strong>{name}</strong>
                      <small>
                        {profile.zone} · {colorName(profile.accent)}
                      </small>
                    </div>
                  </div>
                  <div className="sample-body">
                    <div className="sample-nav">
                      {pages.map((i) => {
                        const { title: page, Icon } = navigation[i];
                        return (
                          <button key={page} onClick={() => go(i)} aria-label={"Open " + page}>
                            <Icon />
                            <span>{page}</span>
                          </button>
                        );
                      })}
                    </div>
                    <div className="sample-content">
                      {workspace ? (
                        <Dashboard workspace={workspace} />
                      ) : (
                        <>
                          <div className="line">
                            <h3>Setup progress</h3>
                            <strong className="count">{count} / {steps.length}</strong>
                          </div>
                          {steps.map((key) => (
                            <button className="result" key={key} onClick={() => open(key)}>
                              {tasks[key].step}
                              {done[key] ? <Check className="ok" /> : <ChevronRight />}
                            </button>
                          ))}
                          <small>Sign in to see activity and team metrics.</small>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              </div>
              <small>Choose a destination to leave this preview and open its settings.</small>
            </>
          )}
          {modal === "apply" && (
            <>
              <p>
                Apply {profile.name}, {profile.zone} and {colorName(profile.accent)} to this workspace? Members
                will see these settings.
              </p>
              <button className="primary" disabled={busy || !editable} onClick={() => void submit()}>
                Apply changes
              </button>
            </>
          )}
          {modal === "reset" && (
            <>
              <p>Discard this tab’s draft and return to the default settings?</p>
              <button
                className="primary"
                onClick={() => {
                  setProfile(empty);
                  setConfirmed([]);
                  go("overview");
                }}
              >
                Discard draft
              </button>
            </>
          )}
          {modal === "details" && (
            <>
              <h3>{name}</h3>
              <p>
                {workspace ? workspace.capability.replaceAll("_", " ") : "Local draft"} · {profile.zone}
              </p>
              <button className="result" onClick={() => go("profile")}>
                Workspace profile
                <ChevronRight />
              </button>
              {workspace?.desk && (
                <button className="result" disabled={busy || dirty} onClick={() => void submit(true, true)}>
                  Sign out and switch workspace <ArrowRight />
                </button>
              )}
              {workspace ? (
                <button className="result" disabled={busy} onClick={() => void submit(true)}>
                  Sign out
                  <LogOut />
                </button>
              ) : (
                <button className="result" onClick={() => go("security")}>
                  Check access
                  <ShieldCheck />
                </button>
              )}
            </>
          )}
        </Modal>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
