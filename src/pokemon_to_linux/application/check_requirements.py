"""Caso de uso: ¿tiene el sistema lo que necesita este juego?

Comprobaciones:

- **Sesión gráfica**: Wine necesita X11 (o XWayland).
- **OpenGL con los bits del juego**: Pokémon Z (mkxp-z) es de 32 bits e
  importa ``opengl32.dll``. Wine la implementa con la ``libGL.so.1`` de
  32 bits del sistema; sin ella, mkxp-z falla con *No matching GL pixel
  format available*. Comprobado en Ubuntu 24.04: ``wine32:i386`` no la
  instala si se usa ``--no-install-recommends``.
- **Sistema de ficheros**: en 9P (``/mnt/c`` de WSL) Pokémon Z tarda unos
  2,5 minutos en mostrar el título.
- **Versión de Wine** (si el perfil del juego indica ``min_version``):
  Pokémon Z con Wine 6.0.3 (Ubuntu 22.04) se cierra al empezar con
  *NoMemoryError* en ``PScreen_Options``: el Ruby 1.8 de su mkxp-z recibe
  un tamaño de fichero sin sentido de ``fstat`` (``msvcrt`` de Wine) e
  intenta reservar esa memoria. Con Wine 9.0 funciona.
- **Wine con los bits del juego** (``check_wine_bits``, aparte porque tarda):
  ejecuta el programa de prueba. Que Wine esté instalado no basta: en
  Debian/Ubuntu ``wine64`` sin ``wine32:i386`` no ejecuta Pokémon Z.
"""

from __future__ import annotations

import os

from pokemon_to_linux.application.analyze_game import GameAnalysis
from pokemon_to_linux.application.launch_game import MISSING_32_BIT_HINT
from pokemon_to_linux.domain.profile import GameProfile
from pokemon_to_linux.domain.requirements import CheckStatus, RequirementCheck
from pokemon_to_linux.infrastructure.system.host import HostSystem
from pokemon_to_linux.infrastructure.wine.prefix_manager import PrefixError, PrefixManager
from pokemon_to_linux.infrastructure.wine.wine_manager import WineError, WineInstallation

# Solo los paquetes de Debian/Ubuntu se han probado (Ubuntu 24.04). Los de
# Fedora y Arch son los nombres de sus repositorios, sin probar todavía.
OPENGL_HINTS = {
    32: (
        "Instala OpenGL de 32 bits. Debian/Ubuntu: sudo apt install libgl1:i386 "
        "libgl1-mesa-dri:i386 · Fedora (sin probar): sudo dnf install mesa-libGL.i686 "
        "mesa-dri-drivers.i686 · Arch (sin probar): activa [multilib] y sudo pacman -S "
        "lib32-mesa. "
        "Con drivers propietarios de NVIDIA, instala también su versión de 32 bits."
    ),
    64: (
        "Instala OpenGL. Debian/Ubuntu: sudo apt install libgl1 libgl1-mesa-dri · "
        "Fedora (sin probar): sudo dnf install mesa-libGL mesa-dri-drivers · "
        "Arch (sin probar): sudo pacman -S mesa."
    ),
}

WINE_UPGRADE_HINT = (
    "Instala una versión más nueva de Wine. Ubuntu 22.04 y Debian 12 traen una "
    "antigua en sus repositorios; los paquetes oficiales de WineHQ "
    "(https://gitlab.winehq.org/wine/wine/-/wikis/Download) instalan la última "
    "estable (paquete winehq-stable) en /opt/wine-stable, y Pokémon to Linux la "
    "encuentra allí aunque no esté en el PATH."
)

# Solo se ha medido 9P (WSL). Las carpetas de red se avisan porque cada uno
# de los miles de ficheros del juego viaja por la red, pero no se han medido.
SLOW_FILESYSTEMS = {
    "9p": "carpeta de Windows compartida con WSL",
    "drvfs": "carpeta de Windows compartida con WSL",
    "cifs": "carpeta de red (SMB)",
    "smb3": "carpeta de red (SMB)",
    "nfs": "carpeta de red (NFS)",
    "nfs4": "carpeta de red (NFS)",
    "fuse.sshfs": "carpeta remota (SSHFS)",
}


def check_display(host: HostSystem) -> RequirementCheck:
    label = "Sesión gráfica"
    if display := host.x11_display:
        if host.x11_server_listening() is False:
            # Aviso y no error: si /proc/net/unix no fuera fiable (contenedores),
            # mejor dejar jugar que bloquear por un falso negativo.
            return RequirementCheck(
                "display",
                label,
                CheckStatus.WARNING,
                f"DISPLAY={display}, pero no hay ningún servidor X escuchando en "
                f"{host.x11_socket()}",
                "Lanza el juego desde tu sesión de escritorio. En WSL, comprueba que "
                "WSLg funciona (wsl --update).",
            )
        return RequirementCheck("display", label, CheckStatus.OK, f"X11 en {display}")
    if host.wayland_display:
        return RequirementCheck(
            "display",
            label,
            CheckStatus.WARNING,
            "Wayland sin X11 (DISPLAY no está definido)",
            "Wine necesita XWayland. Activa XWayland en tu escritorio.",
        )
    return RequirementCheck(
        "display",
        label,
        CheckStatus.ERROR,
        "No hay sesión gráfica (ni DISPLAY ni WAYLAND_DISPLAY)",
        "Lanza el juego desde el escritorio, no desde una consola sin pantalla.",
    )


def check_opengl(host: HostSystem, bits: int) -> RequirementCheck:
    label = f"OpenGL de {bits} bits"
    hint = OPENGL_HINTS[bits]
    has_gl = host.has_library("libGL.so.1", bits)
    if has_gl is None:
        return RequirementCheck(
            "opengl", label, CheckStatus.UNKNOWN, "No se puede comprobar (falta ldconfig)"
        )
    if not has_gl:
        return RequirementCheck(
            "opengl", label, CheckStatus.ERROR, f"No hay libGL.so.1 de {bits} bits", hint
        )
    # Con libglvnd, libGL.so.1 solo reparte: hace falta una biblioteca del
    # fabricante (libGLX_mesa.so.0, libGLX_nvidia.so.0…) de los mismos bits.
    if host.has_library("libGLX.so.0", bits):
        vendors = host.libraries_matching("libGLX_", ".so.0", bits) or []
        vendors = [v for v in vendors if v != "libGLX_indirect.so.0"]
        if not vendors:
            return RequirementCheck(
                "opengl",
                label,
                CheckStatus.ERROR,
                f"libGL.so.1 de {bits} bits sin driver (no hay libGLX_*.so.0)",
                hint,
            )
        names = ", ".join(v.removeprefix("libGLX_").removesuffix(".so.0") for v in vendors)
        return RequirementCheck("opengl", label, CheckStatus.OK, f"libGL.so.1 ({names})")
    return RequirementCheck("opengl", label, CheckStatus.OK, "libGL.so.1")


def check_filesystem(host: HostSystem, analysis: GameAnalysis) -> RequirementCheck:
    label = "Carpeta del juego"
    fstype = host.filesystem_type(analysis.path)
    if fstype is None:
        return RequirementCheck(
            "filesystem", label, CheckStatus.UNKNOWN, "No se puede saber el sistema de ficheros"
        )
    if fstype in SLOW_FILESYSTEMS:
        return RequirementCheck(
            "filesystem",
            label,
            CheckStatus.WARNING,
            f"Está en {SLOW_FILESYSTEMS[fstype]} ({fstype}): la carga puede ser mucho más lenta",
            "Copia el juego a una carpeta de Linux (p. ej. ~/Juegos). Medido en WSL: "
            "Pokémon Z tarda unos 2,5 minutos en mostrar el título desde /mnt/c y unos "
            "20 s desde ext4.",
        )
    return RequirementCheck("filesystem", label, CheckStatus.OK, fstype)


def check_wine_version(wine: WineInstallation, profile: GameProfile) -> RequirementCheck | None:
    """¿Es Wine lo bastante nuevo para este juego? ``None`` si el perfil no lo dice."""
    minimum = profile.min_wine_tuple
    if not minimum:
        return None
    label = "Versión de Wine"
    current = wine.version_tuple
    if not current:
        return RequirementCheck(
            "wine_version", label, CheckStatus.UNKNOWN, f"Versión no reconocida: {wine.version}"
        )
    if current >= minimum:
        return RequirementCheck("wine_version", label, CheckStatus.OK, f"Wine {wine.version}")
    return RequirementCheck(
        "wine_version",
        label,
        CheckStatus.ERROR,
        f"Wine {wine.version} es demasiado antiguo para {profile.name}: "
        f"se ha comprobado que funciona con Wine {profile.min_wine} o posterior",
        WINE_UPGRADE_HINT,
    )


def check_system_opengl(host: HostSystem | None = None) -> tuple[RequirementCheck, ...]:
    """OpenGL de 32 y 64 bits, sin mirar ningún juego (para la página de diagnóstico)."""
    host = host or HostSystem()
    return tuple(check_opengl(host, bits) for bits in (32, 64))


def check_requirements(
    analysis: GameAnalysis,
    host: HostSystem | None = None,
    *,
    wine: WineInstallation | None = None,
    profile: GameProfile | None = None,
) -> tuple[RequirementCheck, ...]:
    """Requisitos del sistema. Con ``wine`` y ``profile``, también la versión de Wine."""
    host = host or HostSystem()
    details = analysis.detection.details
    checks = [check_display(host)]
    bits = details.get("bits")
    if details.get("requires_opengl") and bits in OPENGL_HINTS:
        checks.append(check_opengl(host, bits))
    checks.append(check_filesystem(host, analysis))
    if (
        wine is not None
        and profile is not None
        and (version_check := check_wine_version(wine, profile)) is not None
    ):
        checks.append(version_check)
    return tuple(checks)


def check_wine_bits(
    prefixes: PrefixManager, probe_prefixes: PrefixManager, game_id: str, bits: int
) -> RequirementCheck:
    """¿Ejecuta Wine programas de ``bits`` bits?

    Usa el prefijo del juego si ya existe (unos segundos). Si no, crea uno
    temporal en ``probe_prefixes`` y lo borra después, como ``wine --probe``.
    Ctrl+C se propaga, pero el prefijo temporal se borra igualmente.
    """
    label = f"Wine de {bits} bits"
    hint = MISSING_32_BIT_HINT if bits == 32 else "Revisa la instalación de Wine."
    prefix = prefixes.get(game_id)
    where = f"prefijo {game_id}"
    temporary = None
    try:
        if prefix is None:
            temporary = f"comprobacion-{os.getpid()}"
            where = "prefijo temporal"
            try:
                prefix = probe_prefixes.create(temporary, "win64")
            except (PrefixError, WineError) as exc:
                return RequirementCheck(
                    "wine", label, CheckStatus.ERROR, f"No se pudo crear un prefijo: {exc}",
                    "Revisa la instalación de Wine.",
                )  # fmt: skip
        manager = prefixes if temporary is None else probe_prefixes
        result = manager.run_test_program(prefix, bits)
    finally:
        if temporary is not None:
            probe_prefixes.delete(temporary)
    if result.ok:
        return RequirementCheck(
            "wine", label, CheckStatus.OK, f"Ejecuta programas de {bits} bits ({where})"
        )
    return RequirementCheck(
        "wine", label, CheckStatus.ERROR, f"No ejecuta programas de {bits} bits ({where})", hint
    )
