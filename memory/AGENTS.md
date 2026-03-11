# AGENTS.md — Memoria global del proyecto
# Siempre cargado en todos los agentes (no usa progressive disclosure).

## Identidad del proyecto
Sistema multi-agente para análisis y verificación formal de contratos inteligentes Solidity.
Pipeline: ingesta de repositorio → análisis de call graph → especificación formal → tests Halmos → informe.

## Repositorio de contratos
- Framework de desarrollo: Foundry (forge, cast, anvil)
- Framework de tests: Foundry (contratos de test heredan de `Test` o `Script`)
- Directorio de contratos: `src/` (convención Foundry estándar)
- Directorio de tests: `test/`  — los tests de Halmos van en `test/halmos/`
- Versión Solidity target: detectar del `foundry.toml` o `pragma` del contrato en scope
- Comando de compilación: `forge build`
- Comando Halmos: `halmos --contract <NombreTest> --function <nombreTest>`

## Convenciones de naming
- Contratos de test Halmos: `<NombreContrato>HalmosTest`
- Funciones de test Halmos: prefijo `check_` (propiedades formales) o `testFuzz_` (fuzzing)
- Ficheros de especificación formal: `workspace/analysis/formal_spec_<contrato>.md`
- Informe final: `workspace/results/formal_verification_report.md`

## Paths del sistema de ficheros virtual
- /workspace/  → repo clonado, contratos, tests generados
- /knowledge/  → guías aprendidas (FV methodology, Halmos) — persiste entre sesiones
- /memories/   → este fichero y memoria acumulada
- /results/    → outputs de ejecución Halmos, informe

## Reglas de seguridad
- Nunca escribir fuera de /workspace/ sin confirmación humana explícita
- Nunca ejecutar comandos destructivos (rm -rf, git push) sin Gate humano
- Las API keys nunca se pasan al sandbox como argumentos; sólo via env del host

## Estado del proyecto
Fase 1 completada: infraestructura base.
Fases 2-4: pendientes de implementación.
