import { StyleSheet, Text, View, type ViewStyle } from 'react-native';

type BrandLogoProps = {
  variant?: 'light' | 'dark';
  size?: 'small' | 'medium' | 'large';
  style?: ViewStyle;
  showWordmark?: boolean;
};

const SIZES = {
  small: { markWidth: 34, markHeight: 28, wordmark: 23, gap: 8 },
  medium: { markWidth: 46, markHeight: 36, wordmark: 30, gap: 10 },
  large: { markWidth: 58, markHeight: 46, wordmark: 38, gap: 12 },
} as const;

export default function BrandLogo({
  variant = 'light',
  size = 'medium',
  style,
  showWordmark = true,
}: BrandLogoProps) {
  const palette = variant === 'dark'
    ? { wordmark: '#FFFFFF', mark: '#C2F870' }
    : { wordmark: '#10160D', mark: '#75B83C' };
  const dimensions = SIZES[size];

  return (
    <View
      accessible
      accessibilityRole="image"
      accessibilityLabel="LIFTELY"
      style={[styles.container, { gap: dimensions.gap }, style]}
    >
      <View style={{ width: dimensions.markWidth, height: dimensions.markHeight }}>
        <View style={[styles.markStem, { backgroundColor: palette.mark }]} />
        <View style={[styles.markFoot, { backgroundColor: palette.mark }]} />
        <View style={[styles.bar, { backgroundColor: palette.mark }]} />
        <View style={[styles.plateOuter, { backgroundColor: palette.mark }]} />
        <View style={[styles.plateInner, { backgroundColor: palette.mark }]} />
      </View>
      {showWordmark ? (
        <Text numberOfLines={1} style={[styles.wordmark, { color: palette.wordmark, fontSize: dimensions.wordmark }]}>
          LIFTELY
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center' },
  markStem: { position: 'absolute', left: '12%', top: '8%', width: '16%', height: '78%', borderRadius: 3, transform: [{ rotate: '18deg' }] },
  markFoot: { position: 'absolute', left: '12%', bottom: '8%', width: '58%', height: '17%', borderRadius: 3 },
  bar: { position: 'absolute', right: '2%', top: '48%', width: '52%', height: 4, borderRadius: 3 },
  plateOuter: { position: 'absolute', right: '0%', top: '24%', width: 5, height: '54%', borderRadius: 2 },
  plateInner: { position: 'absolute', right: '12%', top: '34%', width: 4, height: '36%', borderRadius: 2 },
  wordmark: { fontWeight: '900', fontStyle: 'italic', letterSpacing: -1.5 },
});
