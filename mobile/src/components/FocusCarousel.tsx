// Carusel orizontal în care cardul din centru e „în față”: pe măsură ce tragi, cardul care pleacă se micșorează
// și se estompează puțin, iar cel care vine crește. Poziția vine din Reanimated, deci efectul urmărește degetul
// pe firul interfeței, fără sacadări.
import { Children, type ComponentRef, type ReactNode, type Ref } from 'react';
import { Platform, ScrollView, type NativeScrollEvent, type NativeSyntheticEvent, type StyleProp, type ViewStyle } from 'react-native';
import Animated, { useAnimatedScrollHandler, useAnimatedStyle, useSharedValue, type SharedValue } from 'react-native-reanimated';

export function FocusCarousel({ step, onSettle, children, contentContainerStyle, ref }: {
  /** Lățimea unui card plus spațiul dintre carduri. */
  step: number;
  onSettle: (e: NativeSyntheticEvent<NativeScrollEvent>) => void;
  children: ReactNode;
  contentContainerStyle?: StyleProp<ViewStyle>;
  ref?: Ref<ComponentRef<typeof ScrollView>>;
}) {
  const x = useSharedValue(0);
  const onScroll = useAnimatedScrollHandler((e) => {
    x.set(e.contentOffset.x);
  });
  return (
    <Animated.ScrollView ref={ref as never} horizontal showsHorizontalScrollIndicator={false} snapToInterval={step} decelerationRate="fast"
      onScroll={onScroll} scrollEventThrottle={16}
      onMomentumScrollEnd={onSettle} onScrollEndDrag={Platform.OS === 'web' ? onSettle : undefined}
      contentContainerStyle={contentContainerStyle}>
      {Children.map(children, (child, i) => <Focus i={i} x={x} step={step}>{child}</Focus>)}
    </Animated.ScrollView>
  );
}

function Focus({ i, x, step, children }: { i: number; x: SharedValue<number>; step: number; children: ReactNode }) {
  const st = useAnimatedStyle(() => {
    // 0 când cardul e în centru, 1 când e la o poziție distanță
    const d = Math.min(1, Math.abs(x.get() - i * step) / step);
    return { opacity: 1 - 0.28 * d, transform: [{ scale: 1 - 0.06 * d }] };
  });
  return <Animated.View style={st}>{children}</Animated.View>;
}
