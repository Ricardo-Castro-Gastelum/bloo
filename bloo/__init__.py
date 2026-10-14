"""BLOO — asistente de voz de escritorio para Omarchy/Hyprland.

BLOO convierte tu voz en acciones sobre el escritorio: abre aplicaciones,
controla la música, cierra ventanas y ejecuta comandos del sistema.

Arquitectura general:

    tecla (hold-to-talk)
        └── bin/bloo press  ──► graba audio (pw-record)
        └── bin/bloo release ─► transcribe (whisper.cpp)
                                └── interpreta intención (reglas + LLM local)
                                    └── ejecuta la acción
                                        └── overlay Quickshell (avatar BLOO)

El paquete usa únicamente la librería estándar de Python; todo lo pesado
(STT, audio, ventanas) se delega a herramientas del sistema.
"""

__version__ = "1.0.0"
__all__ = ["__version__"]
