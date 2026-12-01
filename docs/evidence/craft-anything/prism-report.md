# Investigation report

_No brief was recorded for this investigation._

## What we looked at

- UILib.dll (managed)
- prism.exe (pe)

## What we found

_No findings have been recorded yet._

## Open questions

_None outstanding._

## How this was done

- **Mode:** Deep (the original's code and files could be read)
- **Engines:** builtin
- **Limitations:**
  - Read from the file only; nothing was loaded or run, so reflection and runtime-generated code are not seen.
  - toolchain and packer hints come from markers that can be faked or borrowed

## Evidence ledger

- `ev_3e29d521c59df387be16ecbb5c7d0c906356a1e88d7bff7e4ed3aa2239fc40c7` **core_target_triage** — prism.exe is a program for Windows, built for x86_64 (64-bit). Its internal names were removed (stripped), so most functions will have generated names. (Seen it)
- `ev_6a4afc307ea4b4ffee1a77e331ba771749d8baba1c4707ec8cfac5e12337e489` **managed_assembly_show** — UILib 1.0.0.0: library (dotnet-framework, il-only, anycpu), 223 types, 1721 methods, 11 assembly references, 4 module references, targets .NETFramework,Version=v4.8. (Seen it)

