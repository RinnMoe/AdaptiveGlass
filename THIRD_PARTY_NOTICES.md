# Third-party notices and dependency attribution

AdaptiveGlass is distributed under the Apache License, Version 2.0. The
repository [LICENSE](LICENSE) contains the license text; the root
[NOTICE](NOTICE) contains the AdaptiveGlass attribution followed by the
complete `shayann07/liquidglass` 1.0.0 NOTICE, copied byte-for-byte from the
pinned upstream working copy under
`adaptiveglass-core/src/androidMain/assets/licenses/liquidglass/NOTICE`.

## Pinned runtime dependencies

| Component / coordinate | Version | Declared license | Where it is used |
| --- | --- | --- | --- |
| `shayann07/liquidglass`: `dev.shayxo.liquidglass:liquidglass` | `1.0.0` | Apache-2.0 | Android core backdrop and rendering; transitive Android runtime dependency |
| `shayann07/liquidglass`: `dev.shayxo.liquidglass:liquidglass-material3` | `1.0.0` | Apache-2.0 | Android Material 3 glass controls and navigation; transitive Android runtime dependency of the Material 3 module |
| `org.jetbrains.kotlin:kotlin-stdlib` | `2.4.21` | Apache-2.0 | Common runtime dependency of both modules |
| `org.jetbrains.compose.runtime:runtime` | `1.12.2` | Apache-2.0 | Public API of `adaptiveglass-core` (Compose runtime) |
| `org.jetbrains.compose.ui:ui` | `1.12.2` | Apache-2.0 | Public API of `adaptiveglass-core` (Compose UI types) |
| `org.jetbrains.compose.foundation:foundation` | `1.12.2` | Apache-2.0 | `adaptiveglass-material3` dependency (layout/foundation) |
| `org.jetbrains.compose.material3:material3` | `1.9.0` | Apache-2.0 | `adaptiveglass-material3` Android dependency for stock Material 3 controls and theme types |
| `androidx.activity:activity-compose` | `1.13.0` | Apache-2.0 | Samples/consumers only; not a published library dependency |

The JetBrains Compose coordinates resolve to their platform artifacts and
their own transitive dependencies (including AndroidX Compose and Material 3)
in the tested consumer. Those artifacts keep their respective licenses and
notices; this table is an attribution summary, not a replacement for the
license files shipped with those artifacts.

## Upstream LiquidGlass notice

The pinned upstream project is [shayann07/liquidglass
v1.0.0](https://github.com/shayann07/liquidglass/tree/v1.0.0). Its LICENSE
and NOTICE are kept verbatim at:

- `adaptiveglass-core/src/androidMain/assets/licenses/liquidglass/LICENSE`
- `adaptiveglass-core/src/androidMain/assets/licenses/liquidglass/NOTICE`

The core Android AAR embeds both files under
`assets/licenses/liquidglass/`. Each module's generated `-licenses.zip`
contains the AdaptiveGlass `LICENSE`, root `NOTICE`, and the upstream
`LICENSE`/`NOTICE` under `third-party/liquidglass/`. Published JARs contain
`META-INF/LICENSE` and `META-INF/NOTICE`. The upstream NOTICE records
additional acknowledgments and licenses for ideas from
`chrisbanes/haze`, `Kyant0/AndroidLiquidGlass`, `QWEA0/Liquid-Glass-Android`
and `iyinchao/liquid-glass-studio`; those acknowledgments are preserved in
the copied text and are not reinterpreted by AdaptiveGlass.

## Audit and redistribution obligations

`ci/audit-publication.py` fails unless the root `LICENSE` and `NOTICE`, both
upstream files, JAR `META-INF` copies, and POM license metadata are present
and byte-consistent. Consumers redistributing an application that includes
LiquidGlass must retain the applicable upstream license and notice material;
the library's `-licenses.zip` is provided for that purpose. No Apple code,
assets or system images are licensed or bundled by this repository. The
copyright line "AdaptiveGlass contributors" and the developer metadata in
the POM should be confirmed by the maintainer before a public release; see
[release credentials and decisions](docs/release-credentials.md).
