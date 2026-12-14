# Alpine dualboot + bspwm

UEFI only. Secure Boot off. Create the root partition first (`cfdisk`), `-i` formats it.

| Where | Command |
|---|---|
| live system, after `setup-alpine` (disk: `none`) | `sh alpine.sh -i /dev/ESP /dev/ROOT` |
| installed system, root | `sh /root/alpine.sh -d USERNAME` |
| your user | `sh ~/alpine.sh -c`, then `startx` |
| your user, retro look | `sh rice.sh` |

In the live system: `apk add git && git clone https://github.com/setagram/aster-test`
