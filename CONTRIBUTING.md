# Contribuire a VESTA

Segnalazioni e proposte si aprono come
[issue](https://github.com/Eyx077/VESTA/issues). Le vulnerabilità no: vanno
segnalate in privato, come dice [SECURITY.md](SECURITY.md).

## Accordo di licenza del contributore (CLA)

Una pull request di chi non è l'autore si unisce **solo se il contributore
accetta l'accordo qui sotto**. Senza, la PR resta aperta e non si unisce.

L'accordo lascia al contributore il diritto d'autore sul suo contributo, ma
concede a Tommaso Pieri il diritto di distribuirlo con qualsiasi licenza,
comprese licenze non libere. Serve a poter cambiare in futuro la licenza di
VESTA senza dover rintracciare ogni contributore. Vincola il testo inglese.

**Come si accetta:** scrivere nella descrizione della pull request, dal proprio
account GitHub:

> Ho letto e accetto il CLA di CONTRIBUTING.md, versione 1, per questo e per i
> miei contributi futuri a VESTA.

> **VESTA Contributor License Agreement, version 1**
>
> "You" means the person or legal entity submitting a Contribution. "Author"
> means Tommaso Pieri. "Contribution" means any work of authorship, including
> code, documentation and data, that You submit to the VESTA project (the
> repository github.com/Eyx077/VESTA), by pull request or otherwise, for
> inclusion in it.
>
> 1. *Copyright license.* You grant the Author and the recipients of software
>    distributed by the Author a perpetual, worldwide, non-exclusive, no-charge,
>    royalty-free, irrevocable license to reproduce, prepare derivative works
>    of, publicly display, publicly perform, sublicense and distribute Your
>    Contributions and such derivative works, under any license terms of the
>    Author's choice, including proprietary (non-free) licenses.
> 2. *Patent license.* You grant the Author and those recipients a perpetual,
>    worldwide, non-exclusive, no-charge, royalty-free, irrevocable patent
>    license to make, have made, use, sell, offer for sale, import and otherwise
>    transfer Your Contributions, for any patent claims licensable by You that
>    are necessarily infringed by Your Contributions alone or by their
>    combination with VESTA.
> 3. *Your rights.* You keep the copyright in Your Contributions and may use
>    them for any other purpose.
> 4. *Representations.* You represent that each Contribution is Your original
>    work, or that You have the right to submit it under this agreement, and
>    that You are legally entitled to grant these licenses; if Your employer
>    has rights in Your Contributions, You represent that it has permitted You
>    to make them under this agreement. You will identify any third-party
>    material and its license in the pull request.
> 5. *No warranty.* Contributions are provided "as is", without warranties or
>    conditions of any kind. The Author is not required to use them.
> 6. *Scope.* This agreement applies to the Contribution with which You accept
>    it and to all Your future Contributions to VESTA.

## Come lavorare

Si comincia da [docs/STATO.md](docs/STATO.md) e da
[docs/SVILUPPO.md](docs/SVILUPPO.md). Una PR passa se `python vesta.py prove`
esce con 0. Tutto in italiano, identificatori compresi. Le regole complete sono
in [CLAUDE.md](CLAUDE.md).
