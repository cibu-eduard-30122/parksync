import { Ionicons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import { Platform, type ColorValue } from 'react-native';

import { useParkSync } from '@/lib/store';
import { c, font } from '@/lib/theme';

type IconName = keyof typeof Ionicons.glyphMap;

function TabIcon({ name, color, focused }: { name: IconName; color: ColorValue; focused: boolean }) {
  const outline = `${name}-outline` as IconName;
  return <Ionicons name={focused ? name : outline} size={23} color={typeof color === 'string' ? color : c.sub} />;
}

// Două interfețe, ca la Airbnb: în modul șofer cauți și rezervi, în modul gazdă îți administrezi locurile.
export default function TabLayout() {
  const { mode } = useParkSync();
  const host = mode === 'host';
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: c.brand,
        tabBarActiveBackgroundColor: c.surface,
        tabBarInactiveTintColor: c.faint,
        tabBarLabelStyle: { fontFamily: font.semi, fontSize: 11, marginTop: 2 },
        tabBarStyle: {
          backgroundColor: c.surface,
          borderTopColor: c.line,
          borderTopWidth: 1,
          height: Platform.OS === 'web' ? 68 : 64,
          paddingTop: 8,
          elevation: 0,
        },
        sceneStyle: { backgroundColor: c.bg },
      }}>
      <Tabs.Screen name="index" options={{ title: 'Explorează', href: host ? null : undefined, tabBarIcon: (p) => <TabIcon name="compass" {...p} /> }} />
      <Tabs.Screen name="host" options={{ title: 'Locurile mele', href: host ? undefined : null, tabBarIcon: (p) => <TabIcon name="key" {...p} /> }} />
      <Tabs.Screen name="bookings" options={{ title: host ? 'Rezervări primite' : 'Rezervări', tabBarIcon: (p) => <TabIcon name="time" {...p} /> }} />
      <Tabs.Screen name="profile" options={{ title: 'Profil', tabBarIcon: (p) => <TabIcon name="person" {...p} /> }} />
    </Tabs>
  );
}
