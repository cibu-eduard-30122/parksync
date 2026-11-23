import { Ionicons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import { Platform, type ColorValue } from 'react-native';

import { c, font } from '@/lib/theme';

type IconName = keyof typeof Ionicons.glyphMap;

function TabIcon({ name, color, focused }: { name: IconName; color: ColorValue; focused: boolean }) {
  const outline = `${name}-outline` as IconName;
  return <Ionicons name={focused ? name : outline} size={23} color={typeof color === 'string' ? color : c.sub} />;
}

export default function TabLayout() {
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
      <Tabs.Screen name="index" options={{ title: 'Explorează', tabBarIcon: (p) => <TabIcon name="compass" {...p} /> }} />
      <Tabs.Screen name="bookings" options={{ title: 'Rezervări', tabBarIcon: (p) => <TabIcon name="time" {...p} /> }} />
      <Tabs.Screen name="host" options={{ title: 'Locul meu', tabBarIcon: (p) => <TabIcon name="key" {...p} /> }} />
      <Tabs.Screen name="profile" options={{ title: 'Profil', tabBarIcon: (p) => <TabIcon name="person" {...p} /> }} />
    </Tabs>
  );
}
