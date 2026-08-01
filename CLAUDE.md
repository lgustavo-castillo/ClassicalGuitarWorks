# Mod1 — Arquitectura Medallón (MusicBrainz)

Antes de continuar cualquier trabajo de implementación en este directorio:

1. Leer `PRD.md` — diseño completo aprobado.
2. Leer `PROGRESS.md` — qué está hecho, qué falta, qué bloqueó (si algo bloqueó).
3. Retomar desde el primer paso pendiente de la Secuencia de implementación (`PRD.md` §17), verificando el estado real contra el sistema (¿existe el archivo?, ¿pasan los tests?) antes de asumir que un paso previo quedó completo.

Este proyecto reemplazó una implementación anterior basada en Wikipedia por una basada enteramente en MusicBrainz (ver `PRD.md`, sección "Pivote de arquitectura" y §15). Si aparece código relacionado con Wikipedia, es porque la migración (paso 1) todavía no terminó — no es una fuente de datos activa del diseño actual.

Actualizar `PROGRESS.md` al completar cada paso, no solo el `TodoWrite` de la sesión — es lo que permite retomar el trabajo si la sesión se reinicia.
