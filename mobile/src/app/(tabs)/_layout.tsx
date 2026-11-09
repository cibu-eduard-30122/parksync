import { Ionicons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import type { ColorValue } from 'react-native';

import { colors } from '@/lib/format';

type IconName = keyof typeof Ionicons.glyphMap;

// în RN 0.88 culoarea tab-ului e ColorValue (poate fi null), nu string
function TabIcon({ name, color, size }: { name: IconName; color: ColorValue; size: number }) {
  return <Ionicons name={name} size={size} color={typeof color === 'string' ? color : undefined} />;
}

export default function TabLayout() {
  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: colors.accent,
        headerStyle: { backgroundColor: colors.card },
        headerTitleStyle: { color: colors.ink },
      }}>
      <Tabs.Screen
        name="index"
        options={{ title: 'Hartă', headerShown: false, tabBarIcon: (p) => <TabIcon name="map" {...p} /> }}
      />
      <Tabs.Screen name="list" options={{ title: 'În apropiere', tabBarIcon: (p) => <TabIcon name="list" {...p} /> }} />
      <Tabs.Screen name="favorites" options={{ title: 'Favorite', tabBarIcon: (p) => <TabIcon name="star" {...p} /> }} />
      <Tabs.Screen name="settings" options={{ title: 'Setări', tabBarIcon: (p) => <TabIcon name="settings" {...p} /> }} />
    </Tabs>
  );
}
