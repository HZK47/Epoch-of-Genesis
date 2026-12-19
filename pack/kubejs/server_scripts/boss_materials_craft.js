// BOS-005 (AD-090): boss-tier materials can also be crafted at a higher material cost, without the fight.
// Placeholder balance: 3 netherite ingots + 2 diamond blocks per ingot. Market and expedition routes are separate.
const BOSS_INGOTS = [
  'cataclysm:ignitium_ingot',
  'cataclysm:witherite_ingot',
  'cataclysm:cursium_ingot',
  'cataclysm:enderite_ingot',
  'cataclysm:black_steel_ingot'
];

ServerEvents.recipes(event => {
  BOSS_INGOTS.forEach(id => {
    const name = id.split(':')[1];
    event.shapeless(Item.of(id, 1), [
      '3x minecraft:netherite_ingot',
      '2x minecraft:diamond_block'
    ]).id('cdg:bos005/' + name + '_without_the_fight');
  });
});
