// Notificări locale înainte de începutul și de sfârșitul rezervărilor tale (le programează telefonul, nu serverul).
// Merg și în Expo Go: doar notificările push (de la server) au nevoie de un build propriu.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { Platform } from 'react-native';

import type { Booking } from './api';
import { hhmm } from './format';

const KEY_ENABLED = 'parksync.reminders';
const CHANNEL = 'plecare';
const PREFIX = 'ps-';
/** Cu cât timp înainte anunțăm începutul și sfârșitul rezervării. */
export const LEAD_MIN = 15;
/** După cât timp de la sfârșit întrebăm dacă mașina e încă pe loc. */
const OVERDUE_MIN = 10;

export const remindersSupported = Platform.OS !== 'web';

interface Planned {
  id: string;
  at: number;              // secunde Unix
  title: string;
  body: string;
  bookingId: number;
}

/** Ce notificări ar trebui să existe acum pentru rezervările de șofer. Pur, ca să fie ușor de verificat. */
export function plan(bookings: Booking[], now = Date.now() / 1000): Planned[] {
  const out: Planned[] = [];
  for (const b of bookings) {
    if (b.role !== 'driver' || (b.status !== 'confirmed' && b.status !== 'active')) continue;
    const at = (kind: string, ts: number, title: string, body: string) => {
      if (ts > now + 5) out.push({ id: `${PREFIX}${b.id}-${kind}-${Math.round(b.end_ts)}`, at: ts, title, body, bookingId: b.id });
    };
    const where = b.spot.title;
    if (b.status === 'confirmed') {
      at('start', b.start_ts - LEAD_MIN * 60, `Rezervarea începe la ${hhmm(b.start_ts)}`,
        `${where}. Senzorul locului îți înregistrează sosirea singur.`);
    }
    at('end15', b.end_ts - LEAD_MIN * 60, `Mai ai ${LEAD_MIN} minute la ${where}`,
      `Pleacă până la ${hhmm(b.end_ts)} sau prelungește rezervarea din aplicație.`);
    at('end', b.end_ts, 'E ora de plecare',
      `Rezervarea la ${where} s-a terminat. Gazda se întoarce la ${hhmm(b.host_returns_ts)}.`);
    at('late', b.end_ts + OVERDUE_MIN * 60, 'Mașina e încă pe loc?',
      `Au trecut ${OVERDUE_MIN} minute de la ora de plecare. Întârzierea se plătește dublu și îți scade scorul de încredere.`);
  }
  return out;
}

export async function remindersEnabled(): Promise<boolean> {
  return (await AsyncStorage.getItem(KEY_ENABLED).catch(() => null)) !== '0';
}

let setup: Promise<void> | null = null;

/** O singură dată pe pornire: cum se afișează notificările cu aplicația deschisă și canalul de pe Android. */
export function initReminders(): Promise<void> {
  if (!remindersSupported) return Promise.resolve();
  setup ??= (async () => {
    Notifications.setNotificationHandler({
      handleNotification: async () => ({ shouldPlaySound: true, shouldSetBadge: false, shouldShowBanner: true, shouldShowList: true }),
    });
    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync(CHANNEL, {
        name: 'Ora de plecare',
        description: 'Înainte de începutul și de sfârșitul rezervărilor tale',
        importance: AndroidImportance.HIGH,
        vibrationPattern: [0, 250, 150, 250],
        lightColor: '#FFB81C',
      });
    }
  })().catch(() => undefined);
  return setup;
}

async function permitted(ask: boolean): Promise<boolean> {
  const cur = await Notifications.getPermissionsAsync();
  if (cur.granted || !ask || !cur.canAskAgain) return cur.granted;
  return (await Notifications.requestPermissionsAsync()).granted;
}

/** Cere permisiunea (din Profil). Întoarce dacă notificările pot fi afișate. */
export async function askPermission(): Promise<boolean> {
  if (!remindersSupported) return false;
  await initReminders();
  return permitted(true);
}

export async function setRemindersEnabled(on: boolean): Promise<boolean> {
  await AsyncStorage.setItem(KEY_ENABLED, on ? '1' : '0');
  return on ? askPermission() : false;
}

let queue: Promise<unknown> = Promise.resolve();

/**
 * Aduce notificările programate la zi cu rezervările: le adaugă pe cele noi, le anulează pe cele care nu mai au rost
 * (rezervare încheiată, anulată sau prelungită: id-ul conține ora de sfârșit). `null` = deconectat, se anulează tot.
 * Apelurile se execută pe rând, ca două sincronizări simultane să nu se calce pe picioare.
 */
export function syncReminders(bookings: Booking[] | null): Promise<void> {
  if (!remindersSupported) return Promise.resolve();
  const run = async () => {
    await initReminders();
    const want = bookings && (await remindersEnabled()) ? plan(bookings) : [];
    const have = (await Notifications.getAllScheduledNotificationsAsync())
      .map((n) => n.identifier).filter((id) => id.startsWith(PREFIX));
    const wanted = new Set(want.map((p) => p.id));
    await Promise.all(have.filter((id) => !wanted.has(id)).map((id) => Notifications.cancelScheduledNotificationAsync(id)));
    const missing = want.filter((p) => !have.includes(p.id));
    if (!missing.length || !(await permitted(true))) return;
    for (const p of missing) {
      await Notifications.scheduleNotificationAsync({
        identifier: p.id,
        content: { title: p.title, body: p.body, data: { bookingId: p.bookingId }, color: '#0C1E52' },
        trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date: new Date(p.at * 1000), channelId: CHANNEL },
      });
    }
  };
  const next = queue.then(run, run).catch(() => undefined);
  queue = next;
  return next;
}

/** Rezervarea din notificarea apăsată (din `data.bookingId`), sau null. */
export function bookingOf(resp: Notifications.NotificationResponse | null | undefined): number | null {
  if (!resp || resp.actionIdentifier !== Notifications.DEFAULT_ACTION_IDENTIFIER) return null;
  const id = Number((resp.notification.request.content.data as { bookingId?: unknown } | undefined)?.bookingId);
  return Number.isFinite(id) && id > 0 ? id : null;
}
