# Matriz de compatibilidad

**Que un juego arranque no basta para declararlo compatible.** Cada prueba debe recorrer la lista de funciones de abajo y anotar el entorno exacto en el que se hizo.

## Estados

| Estado | Significado |
|---|---|
| ⬜ No probado | Todavía no hay ninguna prueba registrada |
| 🟥 No funciona | No arranca o falla al poco de empezar |
| 🟧 Parcial | Se puede jugar, pero hay fallos conocidos (se indican en notas) |
| 🟩 Compatible | Pasa todas las funciones de la lista |

## Funciones que hay que probar

1. Inicio y pantalla de título
2. Menús y opciones
3. Exploración del mapa
4. Combate, con sprites animados activados y desactivados
5. Audio (BGM, efectos y cries)
6. Guardar partida
7. Cargar partida
8. Estabilidad: al menos 30 minutos sin cierres

## Resultados

| Juego | Versión | Motor / runtime | Vía | Distro | Arquitectura | Wine / mkxp-z | Prefijo | Estado | Fecha | Notas |
|---|---|---|---|---|---|---|---|---|---|---|
| Pokémon Z | 2.19 | RPG Maker XP · mkxp-z (SDL2 2.0.12) | Wine | Ubuntu 24.04 (WSL2) | x86_64 | 9.0 (Ubuntu 9.0~repack-4build3) | win64 | 🟧 | 2026-11-25 | Arranca y es jugable. Combate y audio sin comprobar. Ver [pruebas del sprint 4](#pruebas-con-wine-sprint-4) |
| Pokémon Z | 2.19 | RPG Maker XP · mkxp-z | mkxp-z nativo | ArkOS (R36S) | aarch64 | — | n/a | ⬜ | — | Después del MVP |

## Entornos Wine probados (programa de prueba)

Resultado de ejecutar el programa de prueba (`test_program.py`), que debe terminar con código 42:

| Distro | Wine | Paquetes | Prefijo | 64 bits | 32 bits |
|---|---|---|---|---|---|
| Ubuntu 24.04 | 9.0 (Ubuntu 9.0~repack-4build3) | `wine64` solo | win64 | ✅ | ❌ `syswow64\ntdll.dll` no encontrado |
| Ubuntu 24.04 | 9.0 (Ubuntu 9.0~repack-4build3) | `wine wine64 wine32:i386` | win64 | ✅ | ✅ |
| Ubuntu 24.04 | 9.0 (Ubuntu 9.0~repack-4build3) | `wine wine64 wine32:i386` | win32 | ❌ (esperado) | ✅ |

Por tanto, **con Pokémon Z (i386) hace falta `wine32:i386` en Debian/Ubuntu**. Se comprueba con `pokemon-to-linux-cli wine --probe`.

Y además **OpenGL de 32 bits** (`libgl1:i386` y `libgl1-mesa-dri:i386`), que `wine32:i386` no instala con `--no-install-recommends`. Se comprueba con `pokemon-to-linux-cli check <carpeta>`.

## Ficha de Pokémon Z v2.19

### Diagnóstico automático (sprint 2)

```
$ pokemon-to-linux-cli analyze "POKEMON Z V2.19"
Pokémon to Linux · diagnóstico

  Carpeta:     …/POKEMON Z V2.19
  Título:      Pokemon Z
  Motor:       RPG Maker XP (detectado, confianza 100%)
  Runtime:     mkxp-z (SDL2 2.0.12)
  RGSS:        RGSS104E.dll (versión 1.04, i386)
  Ejecutable:  Game.exe (i386, 32 bits, gui)
  OpenGL:      sí
  DLL:         16 de sistema, 0 incluidas, 0 redistribuibles, 0 faltan
  Ficheros:    19.070 (873,5 MB)

  Indicios:
    +0.10  Game.ini con sección [Game]
    +0.25  Library=RGSS104E.dll (RGSS1)
    +0.15  Scripts=Data\Scripts.rxdata
    +0.15  RGSS102E.dll, RGSS102J.dll, RGSS104E.dll
    +0.25  526 ficheros .rxdata en Data/
    +0.05  carpetas Graphics/ y Audio/
    +0.05  Game.exe (i386, 32 bits)
    +0.00  Game.exe es mkxp-z

  Advertencias:
    (ninguna)
```

Mismo resultado en Windows 11 y en Ubuntu 24.04. La prueba `tests/integration/test_real_games.py` lo verifica cuando se define `PTL_POKEMON_Z_PATH`.

**Qué significa para el sprint 3 (Wine):**
- **El ejecutable es de 32 bits (i386).** El prefijo Wine tiene que poder ejecutar binarios win32, sea un prefijo win32 o uno WoW64.
- **`Game.exe` importa `OPENGL32.DLL`.** El sistema necesita OpenGL funcional, también en 32 bits si Wine no usa WoW64.
- **SDL2 va enlazado dentro de `Game.exe`.** No hay que buscar `SDL2.dll`.
- **Las 16 DLL que importa `Game.exe` son de sistema** (Wine las implementa todas). No hace falta ningún redistribuible.
- **Las DLL RGSS (1.02 E/J y 1.04 E) son i386 válidas**, aunque mkxp-z no las carga.
- **No hace falta ningún RTP** (`RTP1`, `RTP2` y `RTP3` están vacíos).

### Pruebas con Wine (sprint 4)

Entorno:

| | |
|---|---|
| Sistema | Ubuntu 24.04 en WSL2 (Windows 11), x86_64 |
| Wine | 9.0 (Ubuntu 9.0~repack-4build3), `wine wine64 wine32:i386` |
| OpenGL | Mesa 25.2.8, llvmpipe (por software): WSL no acelera OpenGL de 32 bits |
| Pantalla | Xvfb y WSLg (X11) |
| Prefijo | win64, creado por `pokemon-to-linux-cli run` con el perfil `pokemon-z` |
| Juego | Copiado a ext4 (`/root/games`). Desde `/mnt/c` (9P) funciona igual, pero tarda unos 2,5 minutos en mostrar el título |

Lista de funciones:

| # | Función | Resultado | Notas |
|---|---|---|---|
| 1 | Inicio y pantalla de título | ✅ | Unos 20 s desde que se lanza |
| 2 | Menús y opciones | ✅ | Menú principal, opciones (volumen, velocidad del texto, sprites animados…) y menú de pausa |
| 3 | Exploración del mapa | ✅ | Interior del carruaje y exterior nevado con efectos de clima y niebla |
| 4 | Combate | ⬜ | No se ha llegado a ningún combate en la prueba |
| 5 | Audio | ⬜ | OpenAL se inicia (`ALC_SOFT_pause_device present`), pero no se ha podido escuchar. Una vez, al relanzar justo después de cerrar, falló al abrir el dispositivo (`Error opening OpenAL device`) y el juego se cerró; al volver a lanzarlo, bien |
| 6 | Guardar partida | ✅ | `Game.rxdata` en `<prefijo>/drive_c/users/<usuario>/Saved Games/Pokemon Z`, donde indica el perfil |
| 7 | Cargar partida | ✅ | Tras cerrar con `run` (Ctrl+C) y volver a lanzar: "Continuar" carga la partida en el mismo sitio |
| 8 | Estabilidad (30 min) | ✅ | 33 min sin cierres, con la memoria estable en 375 MB (en el mapa, con animación de clima continua). Cerrado con run (Ctrl+C) sin procesos colgados |

Estado: **🟧 Parcial**. Arranca y se puede jugar; falta comprobar el combate (incluido el problema de los sprites animados), el audio con altavoces y un Linux nativo con GPU (todo se ha probado en WSL2 con llvmpipe).

Las instrucciones de paquetes para Fedora y Arch que da la aplicación no se han probado; tampoco se ha medido la carga desde carpetas de red (solo `/mnt/c` de WSL).

#### Problemas encontrados

| Problema | Causa | Solución en la aplicación |
|---|---|---|
| `Error creating window: No matching GL pixel format available` y el juego no abre | Falta OpenGL de 32 bits: Wine no encuentra `libGL.so.1` de 32 bits (`err:wgl:init_opengl Failed to load libGL`) | `check` y `run` comprueban OpenGL con los bits del juego y explican qué instalar. `run` no lanza el juego sin él (salvo `--ignore-checks`) |
| Pantalla negra durante unos 2,5 minutos | El juego está en `/mnt/c` (9P de WSL) y cargar sus 19.000 ficheros es muy lento | Aviso de sistema de ficheros lento |
| `Failed to load fluidsynth.dll. Midi playback is disabled.` | `fluidsynth.dll` necesita `libglib-2.0-0.dll`, `libportaudio-2.dll`, `libreadline8.dll` y `libsndfile-1.dll`, que el juego no incluye (en Windows pasa igual) | Inofensivo: el juego no trae MIDI. El perfil lo marca como mensaje esperado |
| El nombre por defecto del personaje es el usuario de Linux | Pokémon Essentials toma el nombre del usuario de Windows, y Wine usa el de Linux | Ninguna: es lo esperado |

Para repetir la prueba automática de arranque: `PTL_POKEMON_Z_PATH=… xvfb-run -a pytest -m realgame` (ver [development.md](development.md#pruebas-con-juegos-reales)).

### Pruebas desde la interfaz (sprint 5)

Mismo entorno, con la interfaz en un Xvfb (`tools/manual-test/drive.sh gui`) y sin usar la terminal para jugar:

| Paso | Resultado | Notas |
|---|---|---|
| Añadir la carpeta con «Añadir juego…» | ✅ | Reconoce Pokémon Z, su perfil (🟧 Parcial) y sus problemas conocidos |
| Ficha: requisitos | ✅ | Sesión gráfica, OpenGL de 32 bits (mesa) y ext4: «Listo para jugar» |
| «Jugar» sin prefijo (usuario nuevo) | ✅ | Crea el prefijo y prueba Wine de 32 bits; unos 25 s hasta la pantalla de título |
| «Jugar» con el prefijo de la CLI | ✅ | Usa el mismo prefijo (`pokemon-z`): «Continuar» carga la partida guardada en el sprint 4 |
| «Detener» | ✅ | El juego se cierra; el historial dice «detenido desde la aplicación» |
| Carpeta de partidas | ✅ | Tras el primer lanzamiento, la ficha muestra la ruta dentro del prefijo |

Las funciones del juego (combate, audio) siguen sin comprobar: el estado no cambia.

### Ejecutable de la release (0.1.0a1)

2026-11-28, mismo entorno, con el ejecutable de PyInstaller (`dist/pokemon-to-linux`) en vez del paquete instalado con pip, y datos nuevos (biblioteca vacía, sin prefijo):

| Paso | Resultado | Notas |
|---|---|---|
| `pytest`, `pytest -m "wine or realgame"` | ✅ | 420 pruebas + 13 con Wine y el juego real |
| Arranque de la interfaz | ✅ | Biblioteca vacía con las instrucciones para añadir un juego |
| «Añadir juego…» → ficha | ✅ | «Listo para jugar» |
| «Jugar» sin prefijo | ✅ | Crea el prefijo; ventana del juego a los ~23 s, título y menú principal |
| «Detener» | ✅ | Sin procesos de Wine colgados; historial: 1 vez, «detenido desde la aplicación» |
| Diagnóstico | ✅ | Versión 0.1.0a1, Wine 9.0, OpenGL de 32 y 64 bits |
| `install.sh` / `--uninstall` | ✅ | Ejecutable en `~/.local/bin` y entrada del menú; desinstalar no toca los datos |

### Ubuntu 22.04 con Wine 6.0.3 (sprint 6)

2026-11-28, con el ejecutable de la release 0.1.0a1:

| Dato | Valor |
|---|---|
| Distro | Ubuntu 22.04.5 (máquina virtual de VirtualBox, sesión Wayland con XWayland) |
| Wine | 6.0.3 (Ubuntu 6.0.3~repack-1), el de los repositorios de Ubuntu 22.04 |
| OpenGL | llvmpipe (Mesa 23.2.1): la VM no tiene aceleración 3D |
| Resultado | 🟥 El juego se cierra al empezar |

La ventana del juego se abre y, a los pocos segundos, sale el mensaje *«Script 'PScreen_Options' line 433: NoMemoryError occured. failed to allocate memory»*. Al pulsar OK el juego termina con código 0, así que el log solo muestra el aviso (inofensivo) de `fluidsynth.dll`: el mensaje es una ventana del juego, no sale por la salida de Wine.

No es falta de memoria:

- La línea 433 es `File.read("mkxp.json")`, que lee un fichero de 9 KB para saber si VSync está activo.
- El mkxp-z del juego usa Ruby 1.8.7 (`i386-mingw32`). Desde un script de *preload*, `File.stat("mkxp.json").size` da 9332, pero `File.open("mkxp.json").stat.size` (que usa `fstat` del `msvcrt` de Wine) da 0: `fstat` no devuelve el tamaño real. `File.read` reserva memoria según ese tamaño; cuando sale un valor enorme, Ruby no puede reservarlo y lanza `NoMemoryError`.
- Marcar `Game.exe` como *large address aware* (hasta 4 GB) no lo arregla, y desactivar la memoria compartida de PulseAudio tampoco.

Con Wine 11.0 (WineHQ) en la misma VM, el 2026-11-29, el juego arranca pero va lento. mkxp-z dibuja con llvmpipe porque VirtualBox no tiene la aceleración 3D activada (el kernel dice `Available shader model: Legacy` y 16 MB de VRAM). FPS medidos con F2 en 4 núcleos virtuales: unos 60 en la intro y entre 3 y 35 en la pantalla de título. Con `mesa_glthread=true` no hay una mejora clara (las medidas varían mucho de una vez a otra), así que el perfil no lo pone. Desde este sprint, el diagnóstico avisa del renderizado por software (`renderizado-por-software`).

Con Wine 9.0 (sprint 4) el mismo juego funciona. Entre 7 y 8 no se ha probado, así que el perfil pide `min_version = "9.0"`: `check`, `run` y «Jugar» avisan antes de lanzar y explican cómo instalar el Wine de WineHQ.

### Contenido de la carpeta

Datos obtenidos al analizar los archivos del juego:

- `Game.ini`: `Library=RGSS104E.dll`, `Scripts=Data\Scripts.rxdata`, `Title=Pokemon Z`
- `Game.exe`: mkxp-z (PE32 i386, interfaz gráfica). Importa 16 DLL de sistema, entre ellas `OPENGL32.DLL`. Hay una copia idéntica en `Data/Game.exe`.
- DLL presentes: `RGSS102E.dll`, `RGSS102J.dll`, `RGSS104E.dll`, `fluidsynth.dll`, `gif.dll`, `KleinBitmap.dll`, `rgssdisp.dll`, `rubyscreen.dll`
- Configuración de mkxp-z: `mkxp.json` (`vsync: false`, `enableBlitting: true`…) y `preload.rb` (parche de Zlib)
- `Editor.ini` apunta a `RGSS102E.dll` y `EditorScripts.rxdata`, el editor de Pokémon Essentials. No es el juego.
- Fuentes propias en `Fonts/` (8 TTF)
- Tamaño: unos 915 MB

### Problemas conocidos en PC

Según la documentación del propio juego:

| Síntoma | Solución |
|---|---|
| El juego va demasiado rápido | Desactivar VSync en las opciones del juego |
| Pantalla negra en pantalla completa | Activar FXAA en el driver gráfico |
| Se cierra al sacar un Pokémon | Desactivar los sprites animados |
| Error de OpenGL o barras verdes | Actualizar los drivers. Si no se arregla, la GPU es incompatible |
| `NameError` en Random | Configuración regional que no es española. En Wine, probar con `LANG=es_ES.UTF-8` (no ha aparecido en las pruebas del sprint 4, con `LANG=C.UTF-8`) |
