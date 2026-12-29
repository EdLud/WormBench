# Troubleshooting, Requirements and compatibility

## What you need

- **Worms Armageddon 3.8.1** with WormKit modules enabled: `wkLua.dll` sits
  next to `WA.exe`.
- **Windows 7 or later**, Windows 10 or later recommended. On macOS or
  Linux, Wine or CrossOver works. Windows Vista and XP aren't supported.
- **The Direct3D 9 (shader) renderer**, in WA's graphics options (Advanced options).
  WormBench 1.1 and later switch WA to it.
- **The same WormBench version for every player** in an online match.
- **1.0** has a bug where the custom sprites will be invisible for any resolution that is not a multiple of 4. User reported going from 1366 X 768 to 1360 X 768 as a successful workaround. Fixed in 1.1.
  
## WormKit modules

These WormKit modules don't work:

### wkFKeyRearrange: causes desyncs in online matches

 **Remove `wkFKeyRearrange.dll` from your WA
folder before playing online with WormBench.**


### wkRealTime: WormBench 1.1 and later block it

It doesn't work with WormBench, so `wkRealTime.dll` isn't loaded. wkZRealTime works.

### wkFOW: use WormBench's fog of war instead

wkFOW draws in the same places WormBench does, and WormBench then turns its
drawing off (`wkLua.log` reports "bytes differ"). WormBench has fog of war
built in: select the **Fog of war** add-on in a profile.

### wkZoom: not supported but WormBench has its own Zoom

### Seen working with WormBench

Modules players have used in WormBench matches without known problems:
wkWormNAT2, wkTerrainSync, wkZRealTime, wkRemapKeys, wkSuperFrontend,
wkKick38, wkMapGEN, wkTrackMeBetter381, wkPin and wkWormOrder.

## Reporting a Bug

3+ Types of bugs are possible, in order from highest to least likely: 
ingame weirdness (why does the magnet behave weird), desyncs, crash to desktop

### For ingame weirdness, send:
- **your replay** and a time in that replay at which the weirdness happens + a description

### If a match desyncs, send:

- **every player's replay** of that match (`User/Games/*.WAgame` in each
  WA folder: each machine records its own, and comparing them shows where
  and how they split);
- **the list of `wk*.dll` files** in each player's WA folder;
- each player's `wkLua.log`, if they still have it.

### For a crash, send:

- **your replay**
- **ERRORLOG.txt**
- your `wkLua.log`
