// Ține notificările de plecare la zi cu rezervările (la pornire, la revenirea în aplicație și la fiecare minut)
// și deschide rezervarea când utilizatorul apasă pe o notificare.
import * as Notifications from 'expo-notifications';
import { useRouter } from 'expo-router';
import { useEffect } from 'react';
import { AppState } from 'react-native';

import { api } from '@/lib/api';
import { bookingOf, initReminders, remindersSupported, syncReminders } from '@/lib/reminders';
import { useParkSync } from '@/lib/store';

export function ReminderSync() {
  const router = useRouter();
  const { ready, baseUrl, token } = useParkSync();

  useEffect(() => {
    if (!remindersSupported || !ready) return;
    let alive = true;
    const sync = () => {
      if (!token) return syncReminders(null);
      return api.bookings(baseUrl, token).then((r) => (alive ? syncReminders(r.as_driver) : undefined), () => undefined);
    };
    sync();
    const timer = setInterval(sync, 60_000);
    const sub = AppState.addEventListener('change', (st) => st === 'active' && sync());
    return () => {
      alive = false;
      clearInterval(timer);
      sub.remove();
    };
  }, [ready, baseUrl, token]);

  useEffect(() => {
    if (!remindersSupported || !ready) return;
    initReminders();
    const open = (resp: Notifications.NotificationResponse | null) => {
      const id = bookingOf(resp);
      if (id) router.push(`/booking/${id}`);
    };
    // aplicația pornită chiar de notificare, apoi apăsările cât rulează
    Notifications.getLastNotificationResponseAsync().then((resp) => {
      open(resp);
      if (resp) Notifications.clearLastNotificationResponseAsync().catch(() => undefined);
    }, () => undefined);
    const sub = Notifications.addNotificationResponseReceivedListener(open);
    return () => sub.remove();
  }, [ready, router]);

  return null;
}
