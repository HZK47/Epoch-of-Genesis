# Conditional villager and crop compatibility leads

Easy Villagers and Infinite Trading remain excluded. The [Infinite Trading 1.21.1-6.0 release](https://modrinth.com/mod/infinite-trading/version/1.21.1-6.0-fabric%2Bforge%2Bneo) reports an Easy Villagers auto-trader locking fix and describes optional trade-loop prevention disabled by default. Its behavior, exact selected configuration and protections are not verified.

[Easy Villagers 1.1.45](https://modrinth.com/mod/easy-villagers/version/vkY28WLb) reports fixing breeder removal of the first villager if the second is missing. A [separate issue](https://github.com/henkelmax/easy-villagers/issues/319) reports a 1.1.42 crash serializing malformed trade data from Create: More Features 0.9.69. The maintainer linked a potential invalid-data crash fix and closed the report. Neither fix is proven present or effective in an unselected later binary.

An [independent bridge creator](https://github.com/HikamikaOficial/Trading-Post-Easy-Villagers-Compat-Mod) describes extending Trading Post lookup to stored Easy Villagers traders, and names exact target versions. Trading Post 21.1.1 appears as an unselected project candidate; the excluded mods and unofficial bridge are not installed or selected. Do not add the bridge based solely on this source. If owner decisions change, test villager identity, trade offers, inventory conservation, restock and save/reload on exact versions and configured constraints.

The [Harvest with ease 9.4.0 wiki](https://github.com/Crystal-Nest/harvest-with-ease/wiki/End-user-configuration) documents crop lists, hoe and multi-harvest defaults. Its excluded entry remains unchanged; test crops, permissions and other right-click handlers only if reconsidered.
