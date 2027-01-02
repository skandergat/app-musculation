import { useCallback, useState } from 'react';
import { Alert, TextInput } from 'react-native';
import { useFocusEffect } from 'expo-router';
import { useAuth } from '@/context/AuthContext';
import { useI18n } from '@/context/I18nContext';
import { API_URL, apiFetch } from '@/config/api';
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
import { useAppColorScheme } from '@/context/ColorSchemeContext';
import { parseApiDate } from '@/utils/date';


type Serie = {
  id: number;
  exercice_id: number;
  exercice_nom: string;
  poids: number;
  repetitions: number;
};

type Seance = {
  id: number;
  date_debut: string;
  date_fin: string | null;
  series: Serie[];
};

type ExerciceGroupe = {
  id: number;
  nom: string;
  series: Serie[];
};

const getLocale = (language: string) => {
  switch (language) {
    case 'en':
      return 'en-US';
    case 'de':
      return 'de-DE';
    case 'ar':
      return 'ar-TN';
    default:
      return 'fr-FR';
  }
};

const formaterDate = (iso: string, language: string) => {
  const date = parseApiDate(iso);

  const texte = date.toLocaleDateString(getLocale(language), {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

  return texte.charAt(0).toUpperCase() + texte.slice(1);
};

const formaterHeure = (iso: string, language: string) =>
  parseApiDate(iso).toLocaleTimeString(getLocale(language), {
    hour: '2-digit',
    minute: '2-digit',
  });

const calculerDuree = (debut: string, fin: string, minuteLabel: string) => {
  const ms =
    parseApiDate(fin).getTime() -
    parseApiDate(debut).getTime();

  const minutes = Math.max(
    0,
    Math.round(ms / 60000)
  );

  if (minutes < 60) {
    return `${minutes} ${minuteLabel}`;
  }

  const heures = Math.floor(minutes / 60);
  const reste = minutes % 60;

  return `${heures}h${String(reste).padStart(2, '0')}`;
};

const grouperParExercice = (
  series: Serie[]
): ExerciceGroupe[] => {
  const groupes: ExerciceGroupe[] = [];

  series.forEach((serie) => {
    const groupe = groupes.find(
      (g) => g.id === serie.exercice_id
    );

    if (groupe) {
      groupe.series.push(serie);
    } else {
      groupes.push({
        id: serie.exercice_id,
        nom: serie.exercice_nom,
        series: [serie],
      });
    }
  });

  return groupes;
};

export default function HistoriqueScreen() {
  const { token } = useAuth();
  const { language, t, exerciseName } = useI18n();
  const dark = useAppColorScheme() === 'dark';
  const [seances, setSeances] = useState<Seance[]>([]);
  const [chargement, setChargement] = useState(true);
  const [rafraichissement, setRafraichissement] =
    useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const [seanceSelectionnee, setSeanceSelectionnee] =
    useState<Seance | null>(null);
  const [editionActive, setEditionActive] = useState(false);
  const [seriesEditees, setSeriesEditees] = useState<
    Array<{ id: number; exercice_id: number; poids: string; repetitions: string }>
  >([]);
  const [sauvegardeEdition, setSauvegardeEdition] = useState(false);

  const chargerHistorique = useCallback(async () => {
    try {
      setErreur(null);

      const response = await apiFetch(
        `${API_URL}/historique`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) {
        throw new Error(t('connectionImpossible'));
      }

      const data = await response.json();

      setSeances(data);
    } catch (error: any) {
      setErreur(
        error?.message ?? t('connectionImpossible')
      );
    } finally {
      setChargement(false);
      setRafraichissement(false);
    }
  }, [token, t]);

  useFocusEffect(
    useCallback(() => {
      chargerHistorique();
    }, [chargerHistorique])
  );

  const onRefresh = () => {
    setRafraichissement(true);
    chargerHistorique();
  };

  const commencerEdition = () => {
    if (!seanceSelectionnee) return;
    setSeriesEditees(
      seanceSelectionnee.series.map((serie) => ({
        id: serie.id,
        exercice_id: serie.exercice_id,
        poids: String(serie.poids),
        repetitions: String(serie.repetitions),
      }))
    );
    setEditionActive(true);
  };

  const sauvegarderEditionSeance = async () => {
    if (!seanceSelectionnee || sauvegardeEdition) return;

    const valeurs = seriesEditees.map((serie) => ({
      ...serie,
      poidsNumerique: Number(serie.poids.replace(',', '.')),
      repetitionsNumeriques: Number(serie.repetitions),
    }));

    if (valeurs.some((serie) =>
      !Number.isFinite(serie.poidsNumerique) ||
      serie.poidsNumerique < 0 ||
      serie.poidsNumerique > 1000 ||
      !Number.isInteger(serie.repetitionsNumeriques) ||
      serie.repetitionsNumeriques < 1 ||
      serie.repetitionsNumeriques > 1000
    )) {
      Alert.alert(t('error'), t('invalidWeight') + ' ' + t('invalidReps'));
      return;
    }

    setSauvegardeEdition(true);
    try {
      const response = await apiFetch(
        `${API_URL}/seances/${seanceSelectionnee.id}/historique`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            series: valeurs.map((serie) => ({
              id: serie.id,
              poids: serie.poidsNumerique,
              repetitions: serie.repetitionsNumeriques,
            })),
          }),
        }
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || t('connectionImpossible'));
      }

      const seriesMisesAJour = seanceSelectionnee.series.map((serie) => {
        const valeur = valeurs.find((item) => item.id === serie.id);
        return valeur
          ? {
              ...serie,
              poids: valeur.poidsNumerique,
              repetitions: valeur.repetitionsNumeriques,
            }
          : serie;
      });
      const seanceMiseAJour = {
        ...seanceSelectionnee,
        series: seriesMisesAJour,
      };
      setSeanceSelectionnee(seanceMiseAJour);
      setSeances((anciennes) =>
        anciennes.map((item) =>
          item.id === seanceMiseAJour.id ? seanceMiseAJour : item
        )
      );
      setEditionActive(false);
    } catch (error: any) {
      Alert.alert(t('error'), error?.message || t('connectionImpossible'));
    } finally {
      setSauvegardeEdition(false);
    }
  };

  const supprimerSeanceSelectionnee = async () => {
    if (!seanceSelectionnee || sauvegardeEdition) return;
    setSauvegardeEdition(true);
    try {
      const response = await apiFetch(
        `${API_URL}/seances/${seanceSelectionnee.id}`,
        {
          method: 'DELETE',
          headers: { Authorization: `Bearer ${token}` },
        }
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || t('connectionImpossible'));
      }
      setSeances((anciennes) =>
        anciennes.filter((item) => item.id !== seanceSelectionnee.id)
      );
      setSeanceSelectionnee(null);
      setEditionActive(false);
    } catch (error: any) {
      Alert.alert(t('error'), error?.message || t('connectionImpossible'));
    } finally {
      setSauvegardeEdition(false);
    }
  };

  const confirmerSuppressionSeance = () => {
    Alert.alert(t('deleteWorkout'), t('deleteWorkoutConfirm'), [
      { text: t('cancel'), style: 'cancel' },
      {
        text: t('delete'),
        style: 'destructive',
        onPress: () => { void supprimerSeanceSelectionnee(); },
      },
    ]);
  };

  if (chargement) {
    return (
      <SafeAreaView style={[styles.centre, dark && styles.containerDark]}>
        <ActivityIndicator
          size="large"
          color="#75B83C"
        />
      </SafeAreaView>
    );
  }

  if (erreur) {
    return (
      <SafeAreaView style={[styles.centre, dark && styles.containerDark]}>
        <Text style={[styles.erreurTitre, dark && styles.textDark]}>
          {t('connectionImpossible')}
        </Text>

        <Text style={styles.erreurTexte}>
          {erreur}
        </Text>

        <Text style={[styles.erreurAide, dark && styles.mutedDark]}>
          {t('connectionServerHelp')}
        </Text>
      </SafeAreaView>
    );
  }

  /*
   * ÉCRAN DÉTAIL
   */
  if (seanceSelectionnee) {
    const groupes = grouperParExercice(
      seanceSelectionnee.series
    );

    return (
      <SafeAreaView style={[styles.container, dark && styles.containerDark]}>
        <StatusBar barStyle={dark ? 'light-content' : 'dark-content'} />

        <View style={styles.detailHeader}>
          <TouchableOpacity
            activeOpacity={0.7}
            onPress={() =>
              setSeanceSelectionnee(null)
            }
            style={styles.boutonRetour}
          >
            <Text style={styles.flecheRetour}>
              ‹
            </Text>

            <Text style={styles.retourTexte}>
              {t('history')}
            </Text>
          </TouchableOpacity>

          <Text style={[styles.detailTitre, dark && styles.textDark]}>
            {t('sessionDetails')}
          </Text>
        </View>

        <FlatList
          data={groupes}
          keyExtractor={(item) => String(item.id)}
          contentContainerStyle={
            styles.detailListe
          }
          ListHeaderComponent={
            <View style={[styles.resumeCarte, dark && styles.cardDark]}>
              <Text style={[styles.dateDetail, dark && styles.textDark]}>
                {formaterDate(seanceSelectionnee.date_debut, language)}
              </Text>

              <Text style={[styles.infoDetail, dark && styles.mutedDark]}>
                {formaterHeure(seanceSelectionnee.date_debut, language)}

                {seanceSelectionnee.date_fin
                  ? `  ·  ${calculerDuree(
                      seanceSelectionnee.date_debut,
                      seanceSelectionnee.date_fin,
                      t('durationMinutes')
                    )}`
                  : ''}
              </Text>

              <View style={styles.statsLigne}>
                <View style={styles.stat}>
                  <Text style={[styles.statValeur, dark && styles.textDark]}>
                    {groupes.length}
                  </Text>

                  <Text style={[styles.statLabel, dark && styles.mutedDark]}>
                    {t('exercisesLabel')}
                  </Text>
                </View>

                <View style={styles.separateur} />

                <View style={styles.stat}>
                  <Text style={[styles.statValeur, dark && styles.textDark]}>
                    {seanceSelectionnee.series.length}
                  </Text>

                  <Text style={[styles.statLabel, dark && styles.mutedDark]}>
                    {t('setsLabel')}
                  </Text>
                </View>
              </View>
              <View style={styles.actionsDetail}>
                {editionActive ? (
                  <>
                    <TouchableOpacity
                      style={[styles.boutonAction, dark && styles.boutonActionDark]}
                      disabled={sauvegardeEdition}
                      onPress={() => setEditionActive(false)}
                    >
                      <Text style={styles.texteAction}>{t('cancel')}</Text>
                    </TouchableOpacity>
                    <TouchableOpacity
                      style={styles.boutonActionPrincipal}
                      disabled={sauvegardeEdition}
                      onPress={() => void sauvegarderEditionSeance()}
                    >
                      <Text style={styles.texteActionPrincipal}>
                        {sauvegardeEdition ? t('saving') : t('saveChanges')}
                      </Text>
                    </TouchableOpacity>
                  </>
                ) : (
                  <TouchableOpacity
                    style={styles.boutonActionPrincipal}
                    onPress={commencerEdition}
                  >
                    <Text style={styles.texteActionPrincipal}>{t('editWorkout')}</Text>
                  </TouchableOpacity>
                )}
                <TouchableOpacity
                  style={styles.boutonSuppression}
                  disabled={sauvegardeEdition}
                  onPress={confirmerSuppressionSeance}
                >
                  <Text style={styles.texteSuppression}>{t('deleteWorkout')}</Text>
                </TouchableOpacity>
              </View>
            </View>
          }
          renderItem={({ item }) => (
            <View style={[styles.exerciceCarte, dark && styles.cardDark]}>
              <Text style={[styles.exerciceNomDetail, dark && styles.textDark]}>
                {exerciseName(item.nom)}
              </Text>

              {item.series.map(
                (serie, index) => (
                  <View
                    key={serie.id}
                    style={styles.serieLigne}
                  >
                    <View
                      style={
                        styles.numeroCercle
                      }
                    >
                      <Text
                        style={
                          styles.numeroTexte
                        }
                      >
                        {index + 1}
                      </Text>
                    </View>

                    {editionActive ? (
                      <TextInput
                        style={[styles.inputEdition, dark && styles.inputEditionDark]}
                        value={seriesEditees.find((item) => item.id === serie.id)?.poids ?? String(serie.poids)}
                        onChangeText={(value) =>
                          setSeriesEditees((items) =>
                            items.map((item) =>
                              item.id === serie.id ? { ...item, poids: value } : item
                            )
                          )
                        }
                        keyboardType="decimal-pad"
                        accessibilityLabel={t('weight')}
                      />
                    ) : (
                      <Text style={[styles.seriePoids, dark && styles.textDark]}>
                        {serie.poids} kg
                      </Text>
                    )}

                    <Text
                      style={
                        styles.multiplication
                      }
                    >
                      ×
                    </Text>

                    {editionActive ? (
                      <TextInput
                        style={[styles.inputEdition, dark && styles.inputEditionDark]}
                        value={seriesEditees.find((item) => item.id === serie.id)?.repetitions ?? String(serie.repetitions)}
                        onChangeText={(value) =>
                          setSeriesEditees((items) =>
                            items.map((item) =>
                              item.id === serie.id ? { ...item, repetitions: value } : item
                            )
                          )
                        }
                        keyboardType="number-pad"
                        accessibilityLabel={t('reps')}
                      />
                    ) : (
                      <Text style={[styles.serieReps, dark && styles.textDark]}>
                        {serie.repetitions} {t('reps')}
                      </Text>
                    )}
                  </View>
                )
              )}
            </View>
          )}
          ListFooterComponent={
            <View style={styles.finDetail}>
              <Text style={[styles.finDetailTexte, dark && styles.mutedDark]}>
                {t('endOfWorkout')}
              </Text>
            </View>
          }
        />
      </SafeAreaView>
    );
  }

  /*
   * ÉCRAN HISTORIQUE
   */
  return (
    <SafeAreaView style={[styles.container, dark && styles.containerDark]}>
      <StatusBar barStyle={dark ? 'light-content' : 'dark-content'} />

      <Text style={[styles.titre, dark && styles.textDark]}>
        {t('history')}
      </Text>

      <FlatList
        data={seances}
        keyExtractor={(item) =>
          String(item.id)
        }
        contentContainerStyle={styles.liste}
        refreshControl={
          <RefreshControl
            refreshing={rafraichissement}
            onRefresh={onRefresh}
            tintColor="#75B83C"
          />
        }
        ListEmptyComponent={
          <Text style={[styles.videTexte, dark && styles.mutedDark]}>
            {t('noCompletedWorkouts')}
          </Text>
        }
        renderItem={({ item }) => {
          const groupes =
            grouperParExercice(item.series);

          const totalSeries =
            item.series.length;

          return (
            <TouchableOpacity
              activeOpacity={0.7}
              onPress={() => {
                setSeanceSelectionnee(item);
              }}
            >
              <View style={[styles.carte, dark && styles.cardDark]}>
                <View
                  style={styles.carteEntete}
                >
                  <Text style={[styles.date, dark && styles.mutedDark]}>
                    {formaterDate(item.date_debut, language)}
                  </Text>

                  {item.date_fin ? (
                    <Text style={styles.duree}>
                      {calculerDuree(
                        item.date_debut,
                        item.date_fin,
                        t('durationMinutes')
                      )}
                    </Text>
                  ) : null}
                </View>

                <Text
                  style={[styles.sousTitre, dark && styles.mutedDark]}
                >
                  {formaterHeure(item.date_debut, language)}
                  {'  ·  '}
                  {groupes.length} {t('exercisesLabel')}
                  {'  ·  '}
                  {totalSeries} {t('setsLabel')}
                </Text>

                {groupes
                  .slice(0, 3)
                  .map((groupe) => (
                    <View
                      key={String(groupe.id)}
                      style={
                        styles.exerciceLigne
                      }
                    >
                      <Text
                        style={[
                          styles.exerciceNom,
                          dark && styles.textDark,
                        ]}
                      >
                        {exerciseName(groupe.nom)}
                      </Text>

                      <Text
                        style={[
                          styles.exerciceDetail,
                          dark && styles.mutedDark,
                        ]}
                      >
                        {groupe.series
                          .map(
                            (serie) =>
                              `${serie.poids}kg × ${serie.repetitions}`
                          )
                          .join('   ')}
                      </Text>
                    </View>
                  ))}

                {groupes.length > 3 && (
                  <Text
                    style={
                      styles.plusExercices
                    }
                  >
                    + {groupes.length - 3} {t('otherExercises')}
                  </Text>
                )}

                <View
                  style={styles.ouvrirLigne}
                >
                  <Text
                    style={styles.ouvrirTexte}
                  >
                    {t('seeDetails')}
                  </Text>

                  <Text
                    style={styles.fleche}
                  >
                    ›
                  </Text>
                </View>
              </View>
            </TouchableOpacity>
          );
        }}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#FFFFFF',
  },
  containerDark: { backgroundColor: '#0B0B0D' },
  cardDark: { backgroundColor: '#1C1C1E' },
  textDark: { color: '#FFFFFF' },
  mutedDark: { color: '#A1A1A6' },

  centre: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  },

  titre: {
    fontSize: 30,
    fontWeight: '700',
    color: '#000000',
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 8,
  },

  liste: {
    paddingHorizontal: 16,
    paddingBottom: 24,
  },

  carte: {
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 18,
    marginBottom: 12,
  },

  carteEntete: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },

  date: {
    fontSize: 17,
    fontWeight: '700',
    color: '#000000',
    flex: 1,
  },

  duree: {
    fontSize: 14,
    fontWeight: '600',
    color: '#75B83C',
  },

  sousTitre: {
    fontSize: 13,
    color: '#8A8A8E',
    marginTop: 4,
    marginBottom: 14,
  },

  exerciceLigne: {
    marginBottom: 10,
  },

  exerciceNom: {
    fontSize: 15,
    fontWeight: '600',
    color: '#000000',
  },

  exerciceDetail: {
    fontSize: 13,
    color: '#8A8A8E',
    marginTop: 2,
  },

  plusExercices: {
    fontSize: 13,
    color: '#8A8A8E',
    marginTop: 2,
    marginBottom: 8,
  },

  ouvrirLigne: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    borderTopWidth: 1,
    borderTopColor: '#E5E5EA',
    paddingTop: 12,
    marginTop: 4,
  },

  ouvrirTexte: {
    fontSize: 14,
    fontWeight: '600',
    color: '#75B83C',
  },

  fleche: {
    fontSize: 24,
    color: '#75B83C',
    lineHeight: 24,
  },

  videTexte: {
    fontSize: 14,
    color: '#8A8A8E',
    textAlign: 'center',
    marginTop: 40,
  },

  erreurTitre: {
    fontSize: 18,
    fontWeight: '700',
    marginBottom: 8,
  },

  erreurTexte: {
    fontSize: 14,
    color: '#FF3B30',
    textAlign: 'center',
    marginBottom: 8,
  },

  erreurAide: {
    fontSize: 13,
    color: '#8A8A8E',
    textAlign: 'center',
  },

  detailHeader: {
    paddingHorizontal: 20,
    paddingTop: 14,
    paddingBottom: 16,
  },

  boutonRetour: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    marginBottom: 12,
  },

  flecheRetour: {
    fontSize: 36,
    color: '#75B83C',
    lineHeight: 36,
    marginRight: 4,
  },

  retourTexte: {
    fontSize: 16,
    fontWeight: '600',
    color: '#75B83C',
  },

  detailTitre: {
    fontSize: 30,
    fontWeight: '700',
    color: '#000000',
  },

  detailListe: {
    paddingHorizontal: 16,
    paddingBottom: 40,
  },

  resumeCarte: {
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 20,
    marginBottom: 22,
  },

  dateDetail: {
    fontSize: 20,
    fontWeight: '700',
    color: '#000000',
  },

  infoDetail: {
    fontSize: 14,
    color: '#8A8A8E',
    marginTop: 6,
  },

  statsLigne: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 22,
  },

  stat: {
    flex: 1,
    alignItems: 'center',
  },

  statValeur: {
    fontSize: 25,
    fontWeight: '700',
    color: '#000000',
  },

  statLabel: {
    fontSize: 13,
    color: '#8A8A8E',
    marginTop: 3,
  },

  separateur: {
    width: 1,
    height: 40,
    backgroundColor: '#E5E5EA',
  },

  exerciceCarte: {
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 18,
    marginBottom: 12,
  },

  exerciceNomDetail: {
    fontSize: 18,
    fontWeight: '700',
    color: '#000000',
    marginBottom: 12,
  },

  serieLigne: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 9,
    borderTopWidth: 1,
    borderTopColor: '#F0F0F2',
  },

  numeroCercle: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#F2F2F7',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 12,
  },

  numeroTexte: {
    fontSize: 13,
    fontWeight: '700',
    color: '#000000',
  },

  seriePoids: {
    fontSize: 16,
    fontWeight: '700',
    color: '#000000',
  },

  multiplication: {
    fontSize: 16,
    color: '#8A8A8E',
    marginHorizontal: 8,
  },

  serieReps: {
    fontSize: 16,
    fontWeight: '600',
    color: '#000000',
  },

  finDetail: {
    alignItems: 'center',
    paddingVertical: 24,
  },

  finDetailTexte: {
    fontSize: 13,
    color: '#8A8A8E',
  },
  actionsDetail: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginTop: 18,
  },
  boutonAction: {
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#75B83C',
    paddingVertical: 10,
    paddingHorizontal: 14,
  },
  boutonActionDark: {
    backgroundColor: '#242426',
  },
  boutonActionPrincipal: {
    borderRadius: 10,
    backgroundColor: '#75B83C',
    paddingVertical: 10,
    paddingHorizontal: 14,
  },
  texteAction: {
    color: '#75B83C',
    fontWeight: '700',
  },
  texteActionPrincipal: {
    color: '#FFFFFF',
    fontWeight: '700',
  },
  boutonSuppression: {
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#D92D20',
    paddingVertical: 10,
    paddingHorizontal: 14,
  },
  texteSuppression: {
    color: '#D92D20',
    fontWeight: '700',
  },
  inputEdition: {
    minWidth: 64,
    borderWidth: 1,
    borderColor: '#75B83C',
    borderRadius: 8,
    paddingHorizontal: 8,
    paddingVertical: 6,
    fontSize: 15,
    color: '#111111',
    textAlign: 'center',
  },
  inputEditionDark: {
    color: '#FFFFFF',
    backgroundColor: '#242426',
  },
});
