import { useCallback, useState } from 'react';
import { useFocusEffect } from 'expo-router';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  SafeAreaView,
  StatusBar,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { useAuth } from '@/context/AuthContext';
import { useI18n } from '@/context/I18nContext';
import { useAppColorScheme } from '@/context/ColorSchemeContext';
import { API_URL, apiFetch } from '@/config/api';
import { parseApiDate } from '@/utils/date';

type HistoriquePoint = {
  date_debut: string;
  poids_max: number | null;
  repetitions_max: number | null;
  volume: number;
};

type Progression = {
  exercice_id: number;
  exercice_nom: string;
  groupe_musculaire: string | null;
  total_series: number;
  total_seances: number;
  meilleur_poids: number | null;
  meilleures_repetitions: number | null;
  meilleure_serie: number | null;
  volume_total: number;
  historique: HistoriquePoint[];
};

const formatNumber = (value: number | null | undefined) => {
  if (value == null) return '—';
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
};

export default function ProgressionScreen() {
  const { token } = useAuth();
  const { t, exerciseName, muscleGroupName } = useI18n();
  const dark = useAppColorScheme() === 'dark';
  const [items, setItems] = useState<Progression[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const response = await apiFetch(API_URL + '/progression', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error(t('connectionImpossible'));
      setItems(await response.json());
    } catch (err: any) {
      setError(err?.message ?? t('connectionImpossible'));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [token, t]);

  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load])
  );

  if (loading) {
    return (
      <SafeAreaView style={[styles.center, dark && styles.containerDark]}>
        <ActivityIndicator size="large" color="#3D6F1F" />
      </SafeAreaView>
    );
  }

  if (error) {
    return (
      <SafeAreaView style={[styles.center, dark && styles.containerDark]}>
        <Text style={[styles.errorTitle, dark && styles.textDark]}>{t('connectionImpossible')}</Text>
        <Text style={styles.errorText}>{error}</Text>
        <TouchableOpacity style={styles.retry} onPress={() => { setLoading(true); load(); }}>
          <Text style={styles.retryText}>{t('retry')}</Text>
        </TouchableOpacity>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={[styles.container, dark && styles.containerDark]}>
      <StatusBar barStyle={dark ? 'light-content' : 'dark-content'} />
      <FlatList
        data={items}
        keyExtractor={(item) => String(item.exercice_id)}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => { setRefreshing(true); load(); }} />}
        contentContainerStyle={styles.list}
        ListHeaderComponent={
          <View>
            <View style={styles.headerTop}>
              <View style={styles.headerMark}><Text style={styles.headerMarkText}>L</Text></View>
              <Text style={[styles.headerEyebrow, dark && styles.mutedDark]}>LIFTELY / YOUR JOURNEY</Text>
            </View>
            <Text style={[styles.title, dark && styles.textDark]}>{t('progression')}</Text>
            <Text style={[styles.subtitle, dark && styles.mutedDark]}>{t('progressionSubtitle')}</Text>
            <View style={styles.overviewGrid}>
              <View style={[styles.overviewCard, dark && styles.overviewCardDark]}>
                <Text style={styles.overviewValue}>{items.length}</Text>
                <Text style={[styles.overviewLabel, dark && styles.mutedDark]}>{t('exercises')}</Text>
              </View>
              <View style={[styles.overviewCard, dark && styles.overviewCardDark]}>
                <Text style={styles.overviewValue}>{items.reduce((sum, item) => sum + item.total_seances, 0)}</Text>
                <Text style={[styles.overviewLabel, dark && styles.mutedDark]}>{t('workoutsLabel')}</Text>
              </View>
              <View style={[styles.overviewCard, dark && styles.overviewCardDark]}>
                <Text style={styles.overviewValue}>{formatNumber(items.reduce((sum, item) => sum + item.volume_total, 0))}</Text>
                <Text style={[styles.overviewLabel, dark && styles.mutedDark]}>{t('totalVolume')}</Text>
              </View>
            </View>
            <Text style={[styles.sectionEyebrow, dark && styles.mutedDark]}>YOUR EXERCISES</Text>
          </View>
        }
        ListEmptyComponent={
          <View style={styles.empty}>
            <Text style={[styles.emptyTitle, dark && styles.textDark]}>{t('noProgression')}</Text>
            <Text style={[styles.emptyText, dark && styles.mutedDark]}>{t('noProgressionHelp')}</Text>
          </View>
        }
        renderItem={({ item }) => {
          const open = selected === item.exercice_id;
          return (
            <TouchableOpacity
              activeOpacity={0.8}
              onPress={() => setSelected(open ? null : item.exercice_id)}
              style={[styles.card, dark && styles.cardDark]}
            >
              <View style={styles.cardHeader}>
                <View style={styles.flex}>
                  <Text style={[styles.exercise, dark && styles.textDark]}>{exerciseName(item.exercice_nom)}</Text>
                  {!!item.groupe_musculaire && (
                    <Text style={[styles.group, dark && styles.mutedDark]}>{muscleGroupName(item.groupe_musculaire)}</Text>
                  )}
                </View>
                <Text style={[styles.chevron, dark && styles.mutedDark]}>{open ? '⌃' : '⌄'}</Text>
              </View>

              <View style={styles.stats}>
                <View style={styles.stat}>
                  <Text style={[styles.value, dark && styles.textDark]}>{formatNumber(item.meilleur_poids)} kg</Text>
                  <Text style={[styles.label, dark && styles.mutedDark]}>{t('bestWeight')}</Text>
                </View>
                <View style={styles.stat}>
                  <Text style={[styles.value, dark && styles.textDark]}>{formatNumber(item.meilleures_repetitions)}</Text>
                  <Text style={[styles.label, dark && styles.mutedDark]}>{t('bestReps')}</Text>
                </View>
                <View style={styles.stat}>
                  <Text style={[styles.value, dark && styles.textDark]}>{item.total_seances}</Text>
                  <Text style={[styles.label, dark && styles.mutedDark]}>{t('workoutsLabel')}</Text>
                </View>
              </View>

              <Text style={[styles.volume, dark && styles.mutedDark]}>
                {t('totalVolume')}: {formatNumber(item.volume_total)} kg
              </Text>

              {open && (
                <View style={styles.history}>
                  <Text style={[styles.historyTitle, dark && styles.textDark]}>{t('recentProgress')}</Text>
                  {item.historique.map((point, index) => (
                    <View key={point.date_debut + index} style={styles.historyRow}>
                      <Text style={[styles.historyDate, dark && styles.mutedDark]}>
                        {parseApiDate(point.date_debut).toLocaleDateString()}
                      </Text>
                      <Text style={[styles.historyValue, dark && styles.textDark]}>
                        {formatNumber(point.poids_max)} kg × {formatNumber(point.repetitions_max)}
                      </Text>
                      <Text style={[styles.historyVolume, dark && styles.mutedDark]}>
                        {formatNumber(point.volume)} kg
                      </Text>
                    </View>
                  ))}
                </View>
              )}
            </TouchableOpacity>
          );
        }}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F7F9F5' },
  containerDark: { backgroundColor: '#0B0D0B' },
  cardDark: { backgroundColor: '#171D17' },
  textDark: { color: '#F5F7F3' },
  mutedDark: { color: '#A1AAA0' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24, backgroundColor: '#FFFFFF' },
  list: { paddingHorizontal: 18, paddingTop: 14, paddingBottom: 40 },
  headerTop: { flexDirection: 'row', alignItems: 'center', marginBottom: 18 },
  headerMark: { width: 30, height: 30, borderRadius: 10, backgroundColor: '#3D6F1F', alignItems: 'center', justifyContent: 'center', marginRight: 9 },
  headerMarkText: { color: '#10200C', fontWeight: '900', fontSize: 17 },
  headerEyebrow: { fontSize: 9, fontWeight: '900', letterSpacing: 1.8, color: '#778274' },
  title: { fontSize: 32, fontWeight: '900', letterSpacing: -1, color: '#101510', marginBottom: 4 },
  subtitle: { fontSize: 14, color: '#7C8579', marginBottom: 20 },
  overviewGrid: { flexDirection: 'row', gap: 9, marginBottom: 25 },
  overviewCard: { flex: 1, minHeight: 86, borderRadius: 17, backgroundColor: '#FFFFFF', padding: 13, justifyContent: 'center' },
  overviewCardDark: { backgroundColor: '#171D17' },
  overviewValue: { color: '#3D6F1F', fontSize: 23, fontWeight: '900', letterSpacing: -0.5 },
  overviewLabel: { color: '#7C8579', fontSize: 10, fontWeight: '700', marginTop: 4 },
  sectionEyebrow: { fontSize: 9, letterSpacing: 1.8, fontWeight: '900', color: '#899286', marginBottom: 12 },
  card: { backgroundColor: '#FFFFFF', borderRadius: 20, padding: 17, marginBottom: 12, borderWidth: 1, borderColor: '#EDF0E9' },
  cardHeader: { flexDirection: 'row', alignItems: 'center' },
  flex: { flex: 1 },
  exercise: { fontSize: 17, fontWeight: '800', color: '#111811' },
  group: { fontSize: 12, color: '#8A9387', marginTop: 4 },
  chevron: { fontSize: 20, color: '#3D6F1F', marginLeft: 10 },
  stats: { flexDirection: 'row', marginTop: 17, paddingTop: 14, borderTopWidth: 1, borderTopColor: '#EFF1EC' },
  stat: { flex: 1 },
  value: { fontSize: 16, fontWeight: '900', color: '#111811' },
  label: { fontSize: 10, color: '#899286', marginTop: 4, fontWeight: '600' },
  volume: { fontSize: 11, color: '#7D8879', marginTop: 12, fontWeight: '600' },
  history: { marginTop: 14, paddingTop: 14, borderTopWidth: 1, borderTopColor: '#E5E9E1' },
  historyTitle: { fontSize: 13, fontWeight: '800', color: '#111811', marginBottom: 8 },
  historyRow: { flexDirection: 'row', alignItems: 'center', paddingVertical: 8 },
  historyDate: { width: 82, fontSize: 10, color: '#899286' },
  historyValue: { flex: 1, fontSize: 11, fontWeight: '800', color: '#111811' },
  historyVolume: { width: 65, textAlign: 'right', fontSize: 10, color: '#899286' },
  empty: { alignItems: 'center', padding: 40, backgroundColor: '#FFFFFF', borderRadius: 20 },
  emptyTitle: { fontSize: 18, fontWeight: '800', color: '#111811', textAlign: 'center' },
  emptyText: { fontSize: 13, color: '#8A9387', textAlign: 'center', marginTop: 8, lineHeight: 19 },
  errorTitle: { fontSize: 18, fontWeight: '700', marginBottom: 8 },
  errorText: { color: '#FF3B30', textAlign: 'center', marginBottom: 18 },
  retry: { backgroundColor: '#172317', paddingHorizontal: 22, paddingVertical: 12, borderRadius: 12 },
  retryText: { color: '#FFF', fontWeight: '700' },
});
