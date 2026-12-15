// Fiecare grosime e importată direct din folderul ei: indexul pachetului le cere pe toate (18 fișiere per familie).
import { Barlow_400Regular } from '@expo-google-fonts/barlow/400Regular';
import { Barlow_500Medium } from '@expo-google-fonts/barlow/500Medium';
import { Barlow_600SemiBold } from '@expo-google-fonts/barlow/600SemiBold';
import { BarlowCondensed_600SemiBold } from '@expo-google-fonts/barlow-condensed/600SemiBold';
import { BarlowSemiCondensed_600SemiBold } from '@expo-google-fonts/barlow-semi-condensed/600SemiBold';
import { BarlowSemiCondensed_700Bold } from '@expo-google-fonts/barlow-semi-condensed/700Bold';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

import { ReminderSync } from '@/components/ReminderSync';
import { Splash } from '@/components/Splash';
import { ParkSyncProvider } from '@/lib/store';
import { c, font } from '@/lib/theme';

export default function RootLayout() {
  const [loaded] = useFonts({
    Barlow_400Regular, Barlow_500Medium, Barlow_600SemiBold,
    BarlowSemiCondensed_600SemiBold, BarlowSemiCondensed_700Bold, BarlowCondensed_600SemiBold,
  });
  if (!loaded) return <View style={{ flex: 1, backgroundColor: c.bg }} />;
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
    <ParkSyncProvider>
      <ReminderSync />
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: c.bg },
          headerTintColor: c.text,
          headerTitleStyle: { fontFamily: font.semi, fontSize: 17, color: c.text },
          headerShadowVisible: false,
          headerBackButtonDisplayMode: 'minimal',
          contentStyle: { backgroundColor: c.bg },
          animation: 'slide_from_right',
        }}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="auth" options={{ headerShown: false, presentation: 'modal', animation: 'slide_from_bottom' }} />
        <Stack.Screen name="search" options={{ title: 'Planifică parcarea', presentation: 'modal', animation: 'slide_from_bottom' }} />
        <Stack.Screen name="results" options={{ title: 'Potriviri' }} />
        <Stack.Screen name="spot/[id]" options={{ title: 'Loc privat' }} />
        <Stack.Screen name="lot/[id]" options={{ title: 'Parcare publică' }} />
        <Stack.Screen name="booking/[id]" options={{ title: 'Rezervare' }} />
        <Stack.Screen name="host/spot" options={{ title: 'Locul tău' }} />
        <Stack.Screen name="wallet" options={{ title: 'Sold și câștiguri' }} />
        <Stack.Screen name="payments" options={{ title: 'Plăți' }} />
        <Stack.Screen name="brand" options={{ title: 'Semn și pornire' }} />
      </Stack>
      <Splash />
    </ParkSyncProvider>
    </GestureHandlerRootView>
  );
}
