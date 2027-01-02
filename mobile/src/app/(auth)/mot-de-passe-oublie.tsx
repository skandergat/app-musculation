import { useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { router } from 'expo-router';

import { useAuth } from '@/context/AuthContext';
import { useI18n } from '@/context/I18nContext';
import { useAppColorScheme } from '@/context/ColorSchemeContext';

export default function MotDePasseOublieScreen() {
  const { requestPasswordReset } = useAuth();
  const { t } = useI18n();
  const dark = useAppColorScheme() === 'dark';
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');
  const [sent, setSent] = useState(false);

  const envoyerLien = async () => {
    if (sent) {
      router.replace('/connexion');
      return;
    }
    if (!email.trim()) {
      setMessage(t('fillAllFields'));
      return;
    }
    try {
      setLoading(true);
      setMessage('');
      await requestPasswordReset(email);
      setMessage(t('resetEmailSent'));
      setSent(true);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : t('unexpectedError'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={[styles.container, dark && styles.containerDark]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <View style={styles.content}>
        <Pressable onPress={() => router.back()} style={styles.back}>
          <Text style={styles.link}>‹ {t('back')}</Text>
        </Pressable>
        <Text style={[styles.title, dark && styles.textDark]}>
          {t('forgotPassword')}
        </Text>
        <Text style={[styles.subtitle, dark && styles.mutedDark]}>
          {t('resetEmailSent')}
        </Text>
        <TextInput
          style={[styles.input, dark && styles.inputDark]}
          placeholder={t('email')}
          placeholderTextColor={dark ? '#8E8E93' : '#8A8A8E'}
          value={email}
          onChangeText={(value) => { setEmail(value); setMessage(''); }}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="email-address"
          autoComplete="email"
          editable={!sent}
        />
        {message ? (
          <Text
            accessibilityLiveRegion="polite"
            style={[
              styles.message,
              dark && styles.messageDark,
              sent && styles.messageSuccess,
              dark && sent && styles.messageSuccessDark,
            ]}
          >
            {message}
          </Text>
        ) : null}
        <Pressable
          style={[styles.button, dark && styles.buttonDark, loading && styles.disabled]}
          onPress={envoyerLien}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator color="#FFFFFF" />
          ) : (
            <Text style={styles.buttonText}>
              {sent ? t('loginButton') : t('sendResetLink')}
            </Text>
          )}
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#FFFFFF' },
  containerDark: { backgroundColor: '#050806' },
  content: { flex: 1, justifyContent: 'center', alignSelf: 'center', width: '100%', maxWidth: 480, paddingHorizontal: 28, paddingVertical: 28 },
  back: { marginBottom: 24 },
  link: { color: '#75B83C', fontSize: 16, fontWeight: '600' },
  title: { color: '#111111', fontSize: 30, fontWeight: '800', letterSpacing: -0.7, marginBottom: 8 },
  subtitle: { color: '#8A8A8E', fontSize: 15, lineHeight: 22, marginBottom: 24 },
  mutedDark: { color: '#A1A1A6' },
  textDark: { color: '#FFFFFF' },
  input: {
    height: 54,
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#E1E9DD',
    borderRadius: 14,
    paddingHorizontal: 16,
    fontSize: 16,
    color: '#111111',
    marginBottom: 12,
  },
  inputDark: { backgroundColor: '#111813', color: '#FFFFFF', borderColor: '#2B3A2D' },
  button: {
    height: 54,
    borderRadius: 14,
    backgroundColor: '#75B83C',
    justifyContent: 'center',
    alignItems: 'center',
    marginTop: 8,
  },
  buttonDark: { backgroundColor: '#C2F870' },
  disabled: { opacity: 0.7 },
  buttonText: { color: '#0B1208', fontSize: 16, fontWeight: '800' },
  message: { color: '#C62828', fontSize: 14, lineHeight: 20, marginBottom: 8 },
  messageSuccess: { color: '#237A3B' },
  messageDark: { color: '#FF8A80' },
  messageSuccessDark: { color: '#63D985' },
});
