# ArcticOS: what games get (sourced by /usr/bin/steam and arcticos-game).
# - the overlay (MangoHud) in every Vulkan game (its layer, switched on by
#   MANGOHUD=1) and every OpenGL game (its preload shim; $LIB makes the
#   dynamic loader pick /usr/lib or /usr/lib32 for 64- or 32-bit games)
# - GameMode while a game runs (MangoHud asks for it at the first frame)
# Steam itself and its helpers are on MangoHud's blacklist, so nothing is
# drawn over them and they don't switch GameMode on.
# Settings: arcticos-overlay. To start Steam without any of this, once:
#   ARCTICOS_GAME_ENV=0 steam
if [[ ${ARCTICOS_GAME_ENV:-1} != 0 && -x /usr/bin/arcticos-overlay ]]; then
  /usr/bin/arcticos-overlay prepare || true
  __ov=$(/usr/bin/arcticos-overlay | awk '$1=="overlay:"{print $2}')
  __gm=$(/usr/bin/arcticos-overlay | awk '$1=="gamemode:"{print $2}')
  if [[ $__ov == on || $__gm == on ]]; then
    export MANGOHUD=1
    __shim='/usr/$LIB/mangohud/libMangoHud_shim.so'
    case ":${LD_PRELOAD:-}:" in
      *":$__shim:"*) ;;
      *) export LD_PRELOAD="${LD_PRELOAD:+$LD_PRELOAD:}$__shim" ;;
    esac
  fi
  if [[ $__gm == on ]]; then export ARCTICOS_GAMEMODE=1; else unset ARCTICOS_GAMEMODE; fi
  unset __ov __gm __shim
fi
