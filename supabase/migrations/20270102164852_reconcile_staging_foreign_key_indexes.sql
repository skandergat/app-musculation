-- Align staging foreign-key indexes with the production schema.
-- Safe to re-run: every index is created conditionally.
CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON public.sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_templates_user_id ON public.templates(user_id);
CREATE INDEX IF NOT EXISTS idx_template_exercices_exercice_id ON public.template_exercices(exercice_id);
CREATE INDEX IF NOT EXISTS idx_seance_exercices_exercice_id ON public.seance_exercices(exercice_id);
CREATE INDEX IF NOT EXISTS idx_series_seance_id ON public.series(seance_id);
CREATE INDEX IF NOT EXISTS idx_series_exercice_id ON public.series(exercice_id);
