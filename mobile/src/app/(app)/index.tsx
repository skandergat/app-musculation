import { useMemo, useState } from 'react';
import {
  ActivityIndicator, FlatList, Pressable, RefreshControl, SafeAreaView,
  ScrollView, StatusBar, StyleSheet, Text, View, TextInput,
} from 'react-native';
import { useI18n } from '@/context/I18nContext';
import { useAppColorScheme } from '@/context/ColorSchemeContext';
import { useAuth } from '@/context/AuthContext';
import { router } from 'expo-router';
import { API_URL, apiFetch } from '@/config/api';

type Category = 'gym' | 'calisthenics';
type Exercice = { id:number; nom?:string; name?:string; groupe_musculaire?:string; categorie?:Category };

export default function HomeScreen() {
  const { t, exerciseName, muscleGroupName } = useI18n();
  const { token } = useAuth();
  const scheme = useAppColorScheme();
  const dark = scheme === 'dark';
  const [categorieOuverte, setCategorieOuverte] = useState<Category|null>(null);
  const [exercices, setExercices] = useState<Exercice[]>([]);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [erreur, setErreur] = useState<string|null>(null);
  const [recherche, setRecherche] = useState('');
  const [demarrageId, setDemarrageId] = useState<number | null>(null);
  const [exerciceInfo, setExerciceInfo] = useState<Exercice | null>(null);

  const chargerExercices = async (categorie: Category) => {
    try {
      setErreur(null);
      const response = await apiFetch(API_URL + '/exercices?categorie=' + categorie);
      if (!response.ok) throw new Error(t('connectionImpossible'));
      setExercices(await response.json());
    } catch (err:any) {
      setErreur(err?.message ?? t('connectionImpossible'));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const ouvrirCategorie = (categorie: Category) => {
    setCategorieOuverte(categorie);
    setLoading(true);
    chargerExercices(categorie);
  };

  const fermerCategorie = () => {
    setCategorieOuverte(null);
    setExercices([]);
    setRecherche('');
    setErreur(null);
  };

  const demarrerAvecExercice = async (exercice: Exercice) => {
    if (!token || demarrageId !== null) return;

    try {
      setDemarrageId(exercice.id);

      const response = await apiFetch(API_URL + '/seances', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json().catch(() => ({}));

      if (!response.ok || !data.seance_id) {
        throw new Error(data.error || t('cannotStartExercise'));
      }

      const ajoutResponse = await apiFetch(
        API_URL + '/seances/' + data.seance_id + '/exercices',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({ exercice_id: exercice.id }),
        }
      );

      const ajoutData = await ajoutResponse.json().catch(() => ({}));

      if (!ajoutResponse.ok && ajoutResponse.status !== 409) {
        throw new Error(ajoutData.error || t('cannotAddExercise'));
      }

      // Même lorsqu'une séance existante est réutilisée, l'exercice
      // choisi doit être ajouté à cette séance avant d'ouvrir l'écran.
      router.push('/seance');
    } catch (error: any) {
      setDemarrageId(null);
      setErreur(error?.message || t('cannotStartExercise'));
    }
  };

  const exercicesFiltres = useMemo(() => {
    const terme = recherche.trim().toLocaleLowerCase();
    if (!terme) return exercices;

    return exercices.filter((item) => {
      const nom = exerciseName(item.nom ?? item.name ?? '').toLocaleLowerCase();
      const muscle = muscleGroupName(item.groupe_musculaire ?? '').toLocaleLowerCase();
      return nom.includes(terme) || muscle.includes(terme);
    });
  }, [exercices, recherche, exerciseName, muscleGroupName]);

  const actualiser = () => {
    if (!categorieOuverte) return;
    setRefreshing(true);
    chargerExercices(categorieOuverte);
  };

  if (categorieOuverte) {
    const nomCategorie = categorieOuverte === 'gym' ? t('gym') : t('calisthenics');

    if (loading) return (
      <SafeAreaView style={[styles.centered, dark && styles.containerDark]}>
        <ActivityIndicator size="large" color="#75B83C" />
      </SafeAreaView>
    );

    if (erreur) return (
      <SafeAreaView style={[styles.centered, dark && styles.containerDark]}>
        <Pressable style={[styles.boutonRetourErreur, dark && styles.cardDark]} onPress={fermerCategorie}>
          <Text style={styles.retour}>‹</Text>
        </Pressable>
        <Text style={[styles.erreurTitre, dark && styles.textDark]}>{t('connectionImpossible')}</Text>
        <Text style={styles.erreurTexte}>{erreur}</Text>
        <Pressable style={styles.boutonReessayer} onPress={() => { setLoading(true); chargerExercices(categorieOuverte); }}>
          <Text style={styles.texteReessayer}>{t('retry')}</Text>
        </Pressable>
      </SafeAreaView>
    );

    return (
      <SafeAreaView style={[styles.container, dark && styles.containerDark]}>
        <StatusBar barStyle={dark ? 'light-content' : 'dark-content'} />
        <View style={styles.entete}>
          <Pressable style={[styles.boutonRetour, dark && styles.cardDark]} onPress={fermerCategorie}><Text style={styles.retour}>‹</Text></Pressable>
          <View>
            <Text style={[styles.titre, dark && styles.textDark]}>{nomCategorie}</Text>
            <Text style={[styles.sousTitre, dark && styles.mutedDark]}>{exercices.length} {t('exercises')}</Text>
          </View>
        </View>
        <TextInput
          value={recherche}
          onChangeText={setRecherche}
          placeholder={t('searchExercises')}
          placeholderTextColor={dark ? '#8E8E93' : '#8A8A8E'}
          style={[styles.recherche, dark && styles.rechercheDark]}
          autoCapitalize="none"
          autoCorrect={false}
        />
        {exerciceInfo && (
          <View style={styles.infoOverlay}>
            <Pressable style={styles.infoBackdrop} onPress={() => setExerciceInfo(null)} />
            <View style={[styles.infoCarte, dark && styles.infoCarteDark]}>
              <View style={styles.infoEntete}>
                <View style={styles.infoTitreBloc}>
                  <Text style={[styles.infoTitre, dark && styles.textDark]}>
                    {exerciseName(exerciceInfo.nom ?? exerciceInfo.name ?? t('exercise'))}
                  </Text>
                  {!!exerciceInfo.groupe_musculaire && (
                    <Text style={[styles.infoSousTitre, dark && styles.mutedDark]}>
                      {muscleGroupName(exerciceInfo.groupe_musculaire)}
                    </Text>
                  )}
                </View>
                <Pressable
                  hitSlop={10}
                  onPress={() => setExerciceInfo(null)}
                  accessibilityLabel={t('close')}
                >
                  <Text style={[styles.infoFermer, dark && styles.textDark]}>×</Text>
                </Pressable>
              </View>
              <Text style={[styles.infoTexte, dark && styles.mutedDark]}>
                {t('exerciseInfoComingSoon')}
              </Text>
            </View>
          </View>
        )}
        <FlatList
          data={exercicesFiltres}
          keyExtractor={(item) => String(item.id)}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={actualiser} />}
          contentContainerStyle={styles.liste}
          renderItem={({item, index}) => (
            <View style={[styles.carteExercice, dark && styles.cardDark]}>
              <View style={styles.numero}><Text style={styles.numeroTexte}>{index + 1}</Text></View>
              <View style={styles.exerciceInfo}>
                <Text style={[styles.nomExercice, dark && styles.textDark]}>{exerciseName(item.nom ?? item.name ?? t('exercise'))}</Text>
                {!!item.groupe_musculaire && <Text style={[styles.muscle, dark && styles.mutedDark]}>{muscleGroupName(item.groupe_musculaire)}</Text>}
              </View>
              <View style={styles.actionsExercice}>
                <Pressable
                  hitSlop={10}
                  style={[styles.actionBouton, dark && styles.actionBoutonDark]}
                  onPress={() => setExerciceInfo(item)}
                  accessibilityLabel={t('exerciseInfo')}
                >
                  <Text style={[styles.infoIcon, dark && styles.textDark]}>ⓘ</Text>
                </Pressable>
                <Pressable
                  hitSlop={10}
                  style={[styles.actionBouton, dark && styles.actionBoutonDark]}
                  onPress={() => demarrerAvecExercice(item)}
                  disabled={demarrageId !== null}
                  accessibilityLabel={t('startExercise')}
                >
                  <Text style={[styles.plusIcon, dark && styles.textDark]}>
                    {demarrageId === item.id ? '…' : '+'}
                  </Text>
                </Pressable>
              </View>
            </View>
          )}
          ListEmptyComponent={<Text style={[styles.vide, dark && styles.mutedDark]}>{recherche.trim() ? t('noSearchResults') : t('noExercises')}</Text>}
        />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={[styles.container, dark && styles.containerDark]}>
      <StatusBar barStyle={dark ? 'light-content' : 'dark-content'} />
      <ScrollView
        style={styles.dashboard}
        contentContainerStyle={styles.dashboardContent}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.dashboardHeader}>
          <View>
            <Text style={[styles.brandKicker, dark && styles.mutedDark]}>TRAIN WITH INTENTION</Text>
            <Text style={[styles.titreHome, dark && styles.textDark]}>LIFTELY<Text style={styles.brandDot}>.</Text></Text>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t('settings')}
            style={[styles.headerAction, dark && styles.headerActionDark]}
            onPress={() => router.push('/parametres')}
          >
            <Text style={[styles.headerActionText, dark && styles.textDark]}>⚙</Text>
          </Pressable>
        </View>

        <View style={[styles.heroCard, dark && styles.heroCardDark]}>
          <View style={styles.heroGlow} />
          <Text style={styles.heroEyebrow}>LIFTELY / YOUR TRAINING SPACE</Text>
          <Text style={styles.heroTitle}>{t('chooseWorkout')}</Text>
          <Text style={styles.heroDescription}>{t('gymDescription')}</Text>
          <View style={styles.heroAccent}><View style={styles.heroAccentLine} /></View>
          <Text style={styles.heroFootnote}>BUILD YOUR ROUTINE · TRACK YOUR EFFORT</Text>
        </View>

        <View style={styles.sectionHeading}>
          <View>
            <Text style={[styles.sectionEyebrow, dark && styles.mutedDark]}>01 / TRAIN</Text>
            <Text style={[styles.sectionTitle, dark && styles.textDark]}>{t('chooseWorkout')}</Text>
          </View>
        </View>

        <Pressable
          style={({pressed}) => [styles.workoutCard, styles.gymCard, pressed && styles.presse]}
          onPress={() => ouvrirCategorie('gym')}
          accessibilityRole="button"
        >
          <View style={styles.workoutCardTop}>
            <Text style={styles.workoutNumber}>01</Text>
            <Text style={styles.workoutArrow}>↗</Text>
          </View>
          <View style={styles.workoutVisual}>
            <View style={styles.halteres}>
              <View style={styles.plateGauche}/><View style={styles.barreHalteres}/><View style={styles.plateDroite}/>
            </View>
          </View>
          <Text style={styles.workoutTitle}>{t('gym')}</Text>
          <Text style={styles.workoutDescription}>{t('gymDescription')}</Text>
          <Text style={styles.workoutAction}>{t('startExercise')}  →</Text>
        </Pressable>

        <Pressable
          style={({pressed}) => [styles.workoutCard, styles.calisthenicsCard, pressed && styles.presse]}
          onPress={() => ouvrirCategorie('calisthenics')}
          accessibilityRole="button"
        >
          <View style={styles.workoutCardTop}>
            <Text style={styles.workoutNumber}>02</Text>
            <Text style={styles.workoutArrow}>↗</Text>
          </View>
          <View style={styles.workoutVisual}>
            <View style={styles.barreCalisthenics}/>
            <View style={styles.corpsCalisthenics}/>
            <View style={styles.brasCalisthenics}/>
          </View>
          <Text style={styles.workoutTitle}>{t('calisthenics')}</Text>
          <Text style={styles.workoutDescription}>{t('calisthenicsDescription')}</Text>
          <Text style={styles.workoutAction}>{t('startExercise')}  →</Text>
        </Pressable>

        <View style={styles.sectionHeading}>
          <View>
            <Text style={[styles.sectionEyebrow, dark && styles.mutedDark]}>02 / YOUR JOURNEY</Text>
            <Text style={[styles.sectionTitle, dark && styles.textDark]}>{t('progression')}</Text>
          </View>
        </View>
        <View style={styles.quickLinks}>
          <Pressable style={[styles.quickLink, dark && styles.quickLinkDark]} onPress={() => router.push('/historique')}>
            <Text style={styles.quickLinkIcon}>◷</Text>
            <Text style={[styles.quickLinkTitle, dark && styles.textDark]}>{t('history')}</Text>
            <Text style={[styles.quickLinkArrow, dark && styles.mutedDark]}>↗</Text>
          </Pressable>
          <Pressable style={[styles.quickLink, dark && styles.quickLinkDark]} onPress={() => router.push('/progression')}>
            <Text style={styles.quickLinkIcon}>↗</Text>
            <Text style={[styles.quickLinkTitle, dark && styles.textDark]}>{t('progression')}</Text>
            <Text style={[styles.quickLinkArrow, dark && styles.mutedDark]}>↗</Text>
          </Pressable>
        </View>
        <Text style={[styles.dashboardFooter, dark && styles.mutedDark]}>LIFTELY · TRAIN WITH INTENTION</Text>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container:{flex:1,backgroundColor:'#FFFFFF'},
  containerDark:{backgroundColor:'#0B0B0D'},
  cardDark:{backgroundColor:'#1C1C1E'},
  textDark:{color:'#FFFFFF'},
  mutedDark:{color:'#A1A1A6'},
  centered:{flex:1,backgroundColor:'#FFFFFF',justifyContent:'center',alignItems:'center',padding:24},
  contenu:{flex:1,padding:20},
  dashboard:{flex:1},
  dashboardContent:{paddingHorizontal:20,paddingTop:14,paddingBottom:34},
  dashboardHeader:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',marginBottom:20},
  brandKicker:{fontSize:10,fontWeight:'800',letterSpacing:2.2,color:'#7A8A78'},
  brandDot:{color:'#75B83C'},
  headerAction:{width:44,height:44,borderRadius:22,backgroundColor:'#F2F5EF',alignItems:'center',justifyContent:'center'},
  headerActionDark:{backgroundColor:'#1C251D'},
  headerActionText:{fontSize:22,color:'#263326'},
  heroCard:{minHeight:190,borderRadius:26,backgroundColor:'#142015',padding:22,justifyContent:'center',overflow:'hidden',marginBottom:28},
  heroCardDark:{backgroundColor:'#142015'},
  heroGlow:{position:'absolute',width:190,height:190,borderRadius:95,backgroundColor:'#294A28',right:-55,top:-55,opacity:0.8},
  heroEyebrow:{color:'#B8D7A7',fontSize:9,fontWeight:'800',letterSpacing:1.8,marginBottom:16},
  heroTitle:{color:'#FFFFFF',fontSize:29,fontWeight:'900',letterSpacing:-0.8,maxWidth:260},
  heroDescription:{color:'#C4D0C2',fontSize:13,lineHeight:19,marginTop:8,maxWidth:270},
  heroAccent:{height:4,width:58,backgroundColor:'#344A31',borderRadius:4,marginTop:18,overflow:'hidden'},
  heroAccentLine:{height:4,width:36,backgroundColor:'#C2F870',borderRadius:4},
  heroFootnote:{color:'#93A58F',fontSize:8,fontWeight:'800',letterSpacing:1.4,marginTop:13},
  sectionHeading:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',marginBottom:14},
  sectionEyebrow:{fontSize:9,fontWeight:'800',letterSpacing:1.8,color:'#8A8A8E',marginBottom:5},
  sectionTitle:{fontSize:21,fontWeight:'800',letterSpacing:-0.4,color:'#111'},
  workoutCard:{minHeight:205,borderRadius:22,padding:20,marginBottom:14,overflow:'hidden'},
  gymCard:{backgroundColor:'#75B83C'},
  calisthenicsCard:{backgroundColor:'#18251A'},
  workoutCardTop:{flexDirection:'row',justifyContent:'space-between',alignItems:'center'},
  workoutNumber:{fontSize:11,fontWeight:'800',letterSpacing:1.5,color:'#FFFFFFB8'},
  workoutArrow:{fontSize:22,color:'#FFFFFF'},
  workoutVisual:{position:'absolute',right:24,top:66,width:90,height:66,borderRadius:20,backgroundColor:'#FFFFFF24',alignItems:'center',justifyContent:'center'},
  workoutTitle:{fontSize:27,fontWeight:'900',color:'#FFFFFF',marginTop:44},
  workoutDescription:{fontSize:13,color:'#FFFFFFE0',marginTop:3,maxWidth:'72%'},
  workoutAction:{fontSize:12,fontWeight:'800',color:'#FFFFFF',marginTop:15,letterSpacing:0.4},
  quickLinks:{flexDirection:'row',gap:12},
  quickLink:{flex:1,minHeight:100,borderRadius:18,backgroundColor:'#F3F6F0',padding:15,justifyContent:'space-between'},
  quickLinkDark:{backgroundColor:'#18221A'},
  quickLinkIcon:{fontSize:22,color:'#75B83C',fontWeight:'800'},
  quickLinkTitle:{fontSize:13,fontWeight:'800',color:'#172017'},
  quickLinkArrow:{position:'absolute',right:14,top:14,fontSize:16,color:'#73806F'},
  dashboardFooter:{textAlign:'center',fontSize:9,fontWeight:'700',letterSpacing:2,color:'#929B90',marginTop:30},
  titreHome:{fontSize:32,fontWeight:'700',color:'#111',marginTop:8},
  sousTitreHome:{fontSize:16,color:'#8A8A8E',marginTop:4,marginBottom:24},
  carte:{minHeight:170,backgroundColor:'#111',borderRadius:22,padding:22,flexDirection:'row',alignItems:'flex-end',marginBottom:14},
  carteCalisthenics:{backgroundColor:'#1A1A1C'},
  icone:{width:76,height:76,borderRadius:18,backgroundColor:'#2C2C2E',justifyContent:'center',alignItems:'center'},
  halteres:{width:52,height:34,flexDirection:'row',alignItems:'center',justifyContent:'center'},
  plateGauche:{width:10,height:28,borderRadius:3,backgroundColor:'#FFF'},
  barreHalteres:{width:26,height:7,borderRadius:3,backgroundColor:'#FFF'},
  plateDroite:{width:10,height:28,borderRadius:3,backgroundColor:'#FFF'},
  barreCalisthenics:{position:'absolute',top:18,width:42,height:5,borderRadius:3,backgroundColor:'#FFF'},
  corpsCalisthenics:{width:9,height:30,borderRadius:5,backgroundColor:'#FFF',transform:[{rotate:'18deg'}]},
  brasCalisthenics:{position:'absolute',width:44,height:7,borderRadius:4,backgroundColor:'#FFF',transform:[{rotate:'-28deg'}],marginTop:5},
  texteCarte:{flex:1,marginLeft:16},
  titreCarte:{color:'#FFF',fontSize:26,fontWeight:'800'},
  descriptionCarte:{color:'#D1D1D6',fontSize:14,marginTop:4},
  chevron:{color:'#FFF',fontSize:36,fontWeight:'300',marginLeft:12},
  presse:{opacity:0.75,transform:[{scale:0.99}]},
  entete:{flexDirection:'row',alignItems:'center',paddingHorizontal:16,paddingTop:10,paddingBottom:14},
  boutonRetour:{width:42,height:42,borderRadius:21,backgroundColor:'#FFF',justifyContent:'center',alignItems:'center',marginRight:12},
  boutonRetourErreur:{position:'absolute',top:20,left:16,width:42,height:42,borderRadius:21,backgroundColor:'#FFF',justifyContent:'center',alignItems:'center'},
  retour:{fontSize:34,lineHeight:36,color:'#111',marginTop:-3},
  titre:{fontSize:28,fontWeight:'800',color:'#111'},
  sousTitre:{fontSize:13,color:'#8A8A8E',marginTop:1},
  liste:{paddingHorizontal:16,paddingBottom:24},
  recherche:{marginHorizontal:16,marginBottom:10,backgroundColor:'#FFF',borderRadius:12,paddingHorizontal:14,height:46,fontSize:15,color:'#111'},
  rechercheDark:{backgroundColor:'#1C1C1E',color:'#FFF'},
  carteExercice:{backgroundColor:'#FFF',borderRadius:12,paddingVertical:14,paddingHorizontal:14,marginBottom:8,flexDirection:'row',alignItems:'center'},
  numero:{width:34,height:34,borderRadius:10,backgroundColor:'#F2F2F7',justifyContent:'center',alignItems:'center',marginRight:12},
  numeroTexte:{fontSize:11,fontWeight:'600',color:'#8A8A8E'},
  exerciceInfo:{flex:1},
  nomExercice:{fontSize:16,fontWeight:'600',color:'#111'},
  muscle:{fontSize:12,color:'#8A8A8E',marginTop:3},
  actionsExercice:{flexDirection:'row',alignItems:'center',marginLeft:10,gap:8},
  actionBouton:{width:38,height:38,borderRadius:19,backgroundColor:'#F2F2F7',justifyContent:'center',alignItems:'center'},
  actionBoutonDark:{backgroundColor:'#2C2C2E'},
  infoIcon:{fontSize:23,color:'#111',lineHeight:25},
  plusIcon:{fontSize:28,fontWeight:'500',color:'#111',lineHeight:30},
  infoOverlay:{position:'absolute',top:0,left:0,right:0,bottom:0,zIndex:20,justifyContent:'flex-end'},
  infoBackdrop:{position:'absolute',top:0,left:0,right:0,bottom:0,backgroundColor:'rgba(0,0,0,0.45)'},
  infoCarte:{backgroundColor:'#FFF',borderTopLeftRadius:24,borderTopRightRadius:24,padding:22,paddingBottom:32,minHeight:190},
  infoCarteDark:{backgroundColor:'#1C1C1E'},
  infoEntete:{flexDirection:'row',alignItems:'flex-start',justifyContent:'space-between'},
  infoTitreBloc:{flex:1,paddingRight:12},
  infoTitre:{fontSize:22,fontWeight:'800',color:'#111'},
  infoSousTitre:{fontSize:14,color:'#8A8A8E',marginTop:5},
  infoFermer:{fontSize:32,lineHeight:32,color:'#111'},
  infoTexte:{fontSize:15,color:'#6E6E73',lineHeight:22,marginTop:22},
  vide:{fontSize:14,color:'#8A8A8E',textAlign:'center',marginTop:30},
  erreurTitre:{fontSize:18,fontWeight:'700',marginBottom:8},
  erreurTexte:{fontSize:14,color:'#FF3B30',textAlign:'center',marginBottom:18},
  boutonReessayer:{backgroundColor:'#111',paddingHorizontal:22,paddingVertical:12,borderRadius:12},
  texteReessayer:{color:'#FFF',fontSize:15,fontWeight:'600'},
});
