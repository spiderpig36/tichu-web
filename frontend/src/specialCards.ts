import type { GameEvent } from './types';

export type SpecialKind='dragon'|'phoenix'|'dog'|'bird';

/** Find every special card in a played combination, ignoring setup and collection events.
 * @param event Public game event.
 * @returns Distinct creature identities present in this play.
 */
export function specialCards(event:GameEvent):SpecialKind[]{
  if(!['play','dragon','phoenix','dog','bird'].includes(event.kind))return [];
  const names:Record<number,SpecialKind>={100:'dragon',50:'phoenix',0:'dog',1:'bird'};
  return [...new Set(event.cards.map(card=>names[card.value]).filter((kind):kind is SpecialKind=>!!kind))];
}
