// Componentele de bază ale interfeței ParkSync.
import { Ionicons } from '@expo/vector-icons';
import * as Haptics from 'expo-haptics';
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import {
  AccessibilityInfo, ActivityIndicator, Animated, Easing, Platform, Pressable, StyleSheet, Text, TextInput, View,
  type StyleProp, type TextInputProps, type TextProps, type TextStyle, type ViewStyle,
} from 'react-native';
import Reanimated, { Easing as REasing, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import Svg, { Circle, Line } from 'react-native-svg';

import { ApiError } from '@/lib/api';
import { initials } from '@/lib/format';
import { c, font, lift, r, scoreColor, sp } from '@/lib/theme';

export type IconName = keyof typeof Ionicons.glyphMap;

// ---------------------------------------------------------------- text
// Scara: 13.5 / 15 / 17 / 24 / 32, plus cifrele mari în varianta îngustă (ca pe indicatoare).
const TEXT: Record<string, TextStyle> = {
  display: { fontFamily: font.headBold, fontSize: 32, lineHeight: 36, letterSpacing: -0.2, color: c.text },
  title: { fontFamily: font.headBold, fontSize: 24, lineHeight: 28, color: c.text },
  h: { fontFamily: font.semi, fontSize: 17, lineHeight: 23, color: c.text },
  body: { fontFamily: font.body, fontSize: 15, lineHeight: 22, color: c.text },
  strong: { fontFamily: font.semi, fontSize: 15, lineHeight: 22, color: c.text },
  sub: { fontFamily: font.body, fontSize: 13.5, lineHeight: 19, color: c.sub },
  label: { fontFamily: font.medium, fontSize: 13.5, lineHeight: 19, color: c.sub },
  num: { fontFamily: font.num, fontSize: 30, lineHeight: 32, color: c.text, fontVariant: ['tabular-nums'] },
};

export function T({ v = 'body', color, style, ...rest }: TextProps & { v?: keyof typeof TEXT; color?: string }) {
  return <Text {...rest} style={[TEXT[v], color ? { color } : null, style]} />;
}

// ---------------------------------------------------------------- mișcare
export function tap() {
  if (Platform.OS !== 'web') Haptics.selectionAsync().catch(() => undefined);
}

export function success() {
  if (Platform.OS !== 'web') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => undefined);
}

/** Trei mărimi de iconițe pentru toată aplicația (UI UX Pro Max: mărimi ca jetoane, nu valori la întâmplare). */
export const ICON = { sm: 16, md: 20, lg: 24 } as const;

/**
 * Iconiță într-un pătrat rotunjit cu fundal deschis în culoarea ei, ca în Setările de pe iPhone: dă culoare și
 * ritm listelor fără să le aglomereze. Culoarea spune ce fel de lucru e (tipul locului, timpul, energia...).
 */
export function IconTile({ icon, color, size = 40 }: { icon: IconName; color: string; size?: number }) {
  return (
    <View accessible={false} importantForAccessibility="no"
      style={{ width: size, height: size, borderRadius: Math.round(size * 0.3), alignItems: 'center', justifyContent: 'center', backgroundColor: `${color}1F` }}>
      <Ionicons name={icon} size={size >= 40 ? ICON.md : ICON.sm} color={color} />
    </View>
  );
}

/** Curba de intrare/ieșire pentru interfață: pornește repede și se așază lin, fără să depășească ținta. */
export const EASE_OUT = Easing.bezier(0.23, 1, 0.32, 1);
const R_EASE_OUT = REasing.bezier(0.23, 1, 0.32, 1);

/** Setarea de sistem „Reduce motion” / „Elimină animațiile”: atunci renunțăm la zboruri, pulsații și arcuri. */
export function useReducedMotion(): boolean {
  const [on, setOn] = useState(false);
  useEffect(() => {
    let alive = true;
    AccessibilityInfo.isReduceMotionEnabled().then((v) => alive && setOn(v), () => undefined);
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setOn);
    return () => {
      alive = false;
      sub.remove();
    };
  }, []);
  return on;
}

/** Apăsare cu răspuns fizic: elementul se strânge puțin și revine. */
export function Press({ children, onPress, disabled, style, outerStyle, scaleTo = 0.975, label, hitSlop }: {
  children: ReactNode; onPress?: () => void; disabled?: boolean; style?: StyleProp<ViewStyle>;
  /** Stilul de așezare (flex, lățime) al zonei apăsabile; `style` e aspectul conținutului. */
  outerStyle?: StyleProp<ViewStyle>; scaleTo?: number; label?: string;
  /** Zonă de atingere în plus în jurul controalelor mici (ținta minimă e 44 pt). */
  hitSlop?: number;
}) {
  // răspuns la atingere: scurt (120 ms), cu ieșire lină și fără arc; pe firul interfeței (Reanimated), ca tot ce atinge degetul
  const scale = useSharedValue(1);
  const pressed = useAnimatedStyle(() => ({ transform: [{ scale: scale.get() }] }));
  const to = (v: number) => scale.set(withTiming(v, { duration: 120, easing: R_EASE_OUT }));
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      disabled={disabled}
      hitSlop={hitSlop}
      style={outerStyle}
      onPressIn={() => to(scaleTo)}
      onPressOut={() => to(1)}
      onPress={() => {
        tap();
        onPress?.();
      }}>
      <Reanimated.View style={[style, pressed, disabled ? { opacity: 0.4 } : null]}>{children}</Reanimated.View>
    </Pressable>
  );
}

/** Grupare simplă. Conținutul apare direct: mișcarea e păstrată pentru ce răspunde la o acțiune. */
export function FadeIn({ children, style }: { children: ReactNode; delay?: number; style?: StyleProp<ViewStyle> }) {
  return <View style={style}>{children}</View>;
}

/** Singura intrare animată din aplicație: foaia de jos a ecranului principal urcă o dată, la deschidere. */
export function Rise({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const [a] = useState(() => new Animated.Value(0));
  useEffect(() => {
    Animated.timing(a, { toValue: 1, duration: 300, easing: EASE_OUT, useNativeDriver: Platform.OS !== 'web' }).start();
  }, [a]);
  return (
    <Animated.View style={[style, { opacity: a, transform: [{ translateY: a.interpolate({ inputRange: [0, 1], outputRange: [36, 0] }) }] }]}>
      {children}
    </Animated.View>
  );
}

// ---------------------------------------------------------------- butoane
export function Button({ label, onPress, kind = 'primary', icon, loading, disabled, style, small }: {
  label: string; onPress?: () => void; kind?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'time'; icon?: IconName;
  loading?: boolean; disabled?: boolean; style?: StyleProp<ViewStyle>; small?: boolean;
}) {
  const fg = kind === 'primary' ? c.onInk : kind === 'danger' ? c.badText : kind === 'time' ? c.onTime : c.text;
  return (
    <Press onPress={onPress} disabled={disabled || loading} label={label} outerStyle={style}
      style={[s.btn, small && s.btnSmall, kind === 'primary' && { backgroundColor: c.ink }, kind === 'secondary' && { backgroundColor: c.sunken },
        kind === 'ghost' && { borderWidth: 1, borderColor: c.line, backgroundColor: c.surface }, kind === 'danger' && { backgroundColor: c.badTint },
        kind === 'time' && { backgroundColor: c.time }]}>
      {loading ? <ActivityIndicator color={fg} /> : (
        <>
          {icon ? <Ionicons name={icon} size={small ? 16 : 18} color={fg} /> : null}
          <Text style={[s.btnText, small && { fontSize: 14.5 }, { color: fg }]}>{label}</Text>
        </>
      )}
    </Press>
  );
}

export function IconButton({ icon, onPress, label, tone = 'surface', floating }: {
  icon: IconName; onPress?: () => void; label: string; tone?: 'surface' | 'ink'; floating?: boolean;
}) {
  return (
    <Press onPress={onPress} label={label}
      style={[s.iconBtn, tone === 'ink' ? { backgroundColor: c.ink } : floating ? null : { borderWidth: 1, borderColor: c.line }, floating && lift(1)]}>
      <Ionicons name={icon} size={20} color={tone === 'ink' ? c.onInk : c.text} />
    </Press>
  );
}

export function Chip({ label, active, onPress, icon, floating }: { label: string; active?: boolean; onPress?: () => void; icon?: IconName; floating?: boolean }) {
  return (
    <Press onPress={onPress} label={label} scaleTo={0.96}
      style={[s.chip, floating ? lift(1) : { borderWidth: 1, borderColor: c.line }, active && { backgroundColor: c.ink, borderColor: c.ink }]}>
      {icon ? <Ionicons name={icon} size={14} color={active ? c.onInk : c.sub} /> : null}
      <Text style={[s.chipText, active && { color: c.onInk }]}>{label}</Text>
    </Press>
  );
}

export function Segmented<V extends string | number>({ options, value, onChange }: {
  options: { value: V; label: string }[]; value: V; onChange: (v: V) => void;
}) {
  return (
    <View style={s.seg}>
      {options.map((o) => (
        <Pressable key={String(o.value)} style={[s.segItem, o.value === value && s.segOn]} accessibilityRole="button"
          onPress={() => {
            tap();
            onChange(o.value);
          }}>
          <Text style={[s.segText, o.value === value && { color: c.text, fontFamily: font.semi }]}>{o.label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

// ---------------------------------------------------------------- suprafețe
export function Card({ children, style, pad = 4 }: { children: ReactNode; style?: StyleProp<ViewStyle>; pad?: number }) {
  return <View style={[s.card, { padding: sp(pad) }, style]}>{children}</View>;
}

/** Listă grupată: un singur fundal, rândurile despărțite de linii fine. */
export function Group({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const items = (Array.isArray(children) ? children.flat() : [children]).filter(Boolean);
  return (
    <View style={[s.group, style]}>
      {items.map((ch, i) => (
        <View key={i} style={i > 0 ? { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: c.line } : null}>{ch}</View>
      ))}
    </View>
  );
}

export type Tone = 'muted' | 'brand' | 'ok' | 'warn' | 'bad' | 'time';
const TONES: Record<Tone, [string, string]> = {
  muted: [c.sunken, c.sub], brand: [c.brandTint, c.brandText], ok: [c.okTint, c.okText], warn: [c.warnTint, c.warnText],
  bad: [c.badTint, c.badText], time: [c.time, c.onTime],
};

export function Tag({ label, tone = 'muted', icon }: { label: string; tone?: Tone; icon?: IconName }) {
  const [bg, fg] = TONES[tone];
  return (
    <View style={[s.tag, { backgroundColor: bg }]}>
      {icon ? <Ionicons name={icon} size={12} color={fg} /> : null}
      <Text style={[s.tagText, { color: fg }]}>{label}</Text>
    </View>
  );
}

export function Row({ k, v, vColor }: { k: string; v: string; vColor?: string }) {
  return (
    <View style={s.row}>
      <T v="sub" style={{ fontSize: 15 }}>{k}</T>
      <T v="strong" color={vColor} style={{ flexShrink: 1, textAlign: 'right' }}>{v}</T>
    </View>
  );
}

export function Notice({ text, tone = 'bad', icon }: { text: string; tone?: 'bad' | 'warn' | 'info'; icon?: IconName }) {
  const fg = tone === 'bad' ? c.badText : tone === 'warn' ? c.warnText : c.brandText;
  const bg = tone === 'bad' ? c.badTint : tone === 'warn' ? c.warnTint : c.brandTint;
  return (
    <View style={[s.notice, { backgroundColor: bg }]}>
      <Ionicons name={icon ?? (tone === 'info' ? 'information-circle' : 'alert-circle')} size={18} color={fg} style={{ marginTop: 1 }} />
      <T v="body" style={{ flex: 1, fontSize: 14, lineHeight: 20 }}>{text}</T>
    </View>
  );
}

export function Empty({ icon, title, text, action }: { icon: IconName; title: string; text: string; action?: ReactNode }) {
  return (
    <View style={s.empty}>
      <Ionicons name={icon} size={30} color={c.faint} />
      <T v="h" style={{ textAlign: 'center', marginTop: 4 }}>{title}</T>
      <T v="sub" style={{ textAlign: 'center', maxWidth: 300, fontSize: 15, lineHeight: 21 }}>{text}</T>
      {action ? <View style={{ marginTop: sp(2) }}>{action}</View> : null}
    </View>
  );
}

export function Loading() {
  return <View style={s.empty}><ActivityIndicator color={c.brand} /></View>;
}

// ---------------------------------------------------------------- identitate și încredere
export function Avatar({ name, size = 44 }: { name: string; size?: number }) {
  return (
    <View style={[s.avatar, { width: size, height: size, borderRadius: size / 2 }]}>
      <Text style={{ fontFamily: font.semi, fontSize: size * 0.38, color: c.sub }}>{initials(name)}</Text>
    </View>
  );
}

/** Inel de progres (0-100). Cu `ticks`, devine un disc de parcare: 12 gradații, ca un cadran. */
export function ScoreRing({ value, size = 56, stroke = 5, color, children, ticks }: {
  value: number; size?: number; stroke?: number; color?: string; children?: ReactNode; ticks?: boolean;
}) {
  const inset = ticks ? 10 : 0;
  const rad = (size - stroke) / 2 - inset, circ = 2 * Math.PI * rad;
  const col = color ?? scoreColor(value);
  const mid = size / 2;
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <Svg width={size} height={size} style={StyleSheet.absoluteFill}>
        {ticks ? Array.from({ length: 12 }, (_, i) => {
          const ang = (i * Math.PI) / 6, long = i % 3 === 0;
          const r1 = mid - 1, r2 = mid - (long ? 7 : 4);
          return <Line key={i} x1={mid + r1 * Math.sin(ang)} y1={mid - r1 * Math.cos(ang)} x2={mid + r2 * Math.sin(ang)} y2={mid - r2 * Math.cos(ang)}
            stroke={long ? c.sub : c.line} strokeWidth={long ? 2 : 1.5} strokeLinecap="round" />;
        }) : null}
        <Circle cx={mid} cy={mid} r={rad} stroke={c.sunken} strokeWidth={stroke} fill="none" />
        <Circle cx={mid} cy={mid} r={rad} stroke={col} strokeWidth={stroke} fill="none" strokeLinecap="round"
          strokeDasharray={`${circ} ${circ}`} strokeDashoffset={circ * (1 - Math.max(0, Math.min(100, value)) / 100)}
          transform={`rotate(-90 ${mid} ${mid})`} />
      </Svg>
      {children ?? <Text style={{ fontFamily: font.num, fontSize: size * 0.36, color: c.text, fontVariant: ['tabular-nums'] }}>{Math.round(value)}</Text>}
    </View>
  );
}

export function Stars({ value, onChange, size = 32 }: { value: number; onChange?: (n: number) => void; size?: number }) {
  return (
    <View style={{ flexDirection: 'row', gap: 6 }}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Pressable key={n} disabled={!onChange} accessibilityLabel={`${n} stele`} onPress={() => {
          tap();
          onChange?.(n);
        }}>
          <Ionicons name={n <= value ? 'star' : 'star-outline'} size={size} color={n <= value ? c.time : c.faint} />
        </Pressable>
      ))}
    </View>
  );
}

// ---------------------------------------------------------------- formulare
/** În browser, câmpurile primesc un contur implicit la focus; îl înlocuim cu bordura noastră. */
export const WEB_NO_OUTLINE = (Platform.OS === 'web' ? { outlineStyle: 'none' } : null) as TextStyle | null;

export function Field({ label, hint, error, style, ...rest }: TextInputProps & { label: string; hint?: string; error?: string | null }) {
  const [focus, setFocus] = useState(false);
  return (
    <View style={{ gap: 6 }}>
      <T v="label">{label}</T>
      <TextInput
        placeholderTextColor={c.faint}
        selectionColor={c.brand}
        {...rest}
        onFocus={(e) => {
          setFocus(true);
          rest.onFocus?.(e);
        }}
        onBlur={(e) => {
          setFocus(false);
          rest.onBlur?.(e);
        }}
        style={[s.input, WEB_NO_OUTLINE, focus && { borderColor: c.brand }, error ? { borderColor: c.bad } : null, style]}
      />
      {error ? <T v="sub" color={c.badText}>{error}</T> : hint ? <T v="sub">{hint}</T> : null}
    </View>
  );
}

export function Stepper({ value, onChange, min, max, step, format }: {
  value: number; onChange: (v: number) => void; min: number; max: number; step: number; format: (v: number) => string;
}) {
  const set = (v: number) => onChange(Math.max(min, Math.min(max, Math.round(v / step) * step)));
  return (
    <View style={s.stepper}>
      <IconButton icon="remove" label="Mai puțin" onPress={() => set(value - step)} />
      <Text style={s.stepperValue}>{format(value)}</Text>
      <IconButton icon="add" label="Mai mult" onPress={() => set(value + step)} />
    </View>
  );
}

// ---------------------------------------------------------------- date
export function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : e instanceof Error ? e.message : 'A apărut o eroare neașteptată.';
}

/** Încarcă date asincron; `reload()` le reîncarcă fără să golească ecranul. */
export function useLoad<D>(fn: () => Promise<D>, deps: unknown[]): { data: D | null; error: string | null; loading: boolean; reload: () => void } {
  const [st, setSt] = useState<{ data: D | null; error: string | null; loading: boolean }>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  const fnRef = useRef(fn);
  useEffect(() => {
    fnRef.current = fn;
  });
  useEffect(() => {
    let alive = true;
    fnRef.current().then(
      (data) => alive && setSt({ data, error: null, loading: false }),
      (e) => alive && setSt((p) => ({ data: p.data, error: errorText(e), loading: false })),
    );
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tick, ...deps]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...st, reload };
}

/** Timpul curent (secunde Unix), actualizat periodic: pentru numărători inverse. */
export function useNow(everyMs = 1000): number {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() / 1000), everyMs);
    return () => clearInterval(t);
  }, [everyMs]);
  return now;
}

const s = StyleSheet.create({
  btn: { height: 52, borderRadius: r.m, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: sp(5) },
  btnSmall: { height: 40, borderRadius: r.s, paddingHorizontal: sp(3.5) },
  btnText: { fontFamily: font.semi, fontSize: 16 },
  iconBtn: { width: 44, height: 44, borderRadius: 22, backgroundColor: c.surface, alignItems: 'center', justifyContent: 'center' },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, height: 36, paddingHorizontal: sp(3.5), borderRadius: r.pill, backgroundColor: c.surface },
  chipText: { fontFamily: font.medium, fontSize: 14.5, color: c.text },
  seg: { flexDirection: 'row', backgroundColor: c.sunken, borderRadius: r.s + 3, padding: 3 },
  segItem: { flex: 1, height: 36, alignItems: 'center', justifyContent: 'center', borderRadius: r.s },
  segOn: { backgroundColor: c.surface, ...lift(1) },
  segText: { fontFamily: font.medium, fontSize: 14.5, color: c.sub },
  card: { backgroundColor: c.surface, borderRadius: r.l },
  group: { backgroundColor: c.surface, borderRadius: r.l, overflow: 'hidden' },
  tag: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingHorizontal: 8, height: 24, borderRadius: r.xs },
  tagText: { fontFamily: font.medium, fontSize: 12.5 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: sp(4), paddingVertical: 8 },
  notice: { flexDirection: 'row', gap: 10, alignItems: 'flex-start', padding: sp(3.5), borderRadius: r.m },
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: sp(8), gap: 6, minHeight: 240 },
  avatar: { backgroundColor: c.sunken, alignItems: 'center', justifyContent: 'center' },
  input: { height: 50, borderRadius: r.m, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface, paddingHorizontal: sp(3.5), color: c.text, fontFamily: font.body, fontSize: 16 },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: sp(2) },
  stepperValue: { minWidth: 70, textAlign: 'center', fontFamily: font.num, fontSize: 24, color: c.text, fontVariant: ['tabular-nums'] },
});
