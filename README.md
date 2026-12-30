# Kay Premium pou Home Assistant (0.7.0)

Yon ekran premium an 6 lang ki li chanm ak aparèy Home Assistant ou genyen, nan nenpòt kay.

*A dark and gold Home Assistant panel in Haitian Creole, French, English, Spanish, Papiamentu and Dutch. Rooms and devices come from your own home.*

## Enstale l

1. Nan Home Assistant, louvri **Settings > Marketplace > Add from link**. Kole `https://github.com/hitprollc/kay-premium`.
2. Louvri **Kay Premium** nan lis la, enstale l, epi rekòmanse Home Assistant.
3. Louvri **Settings > Devices & services > Add integration**, chèche **Kay Premium**, epi konfime.
4. Touche **Kay Premium** nan meni a. Nan dènye etap gid la, ou ka fè li louvri dirèk kòm paj akèy.

Mizajou yo parèt nan **Settings**. Reglaj, chanm ak woutin ou yo rete lè ou fè yon mizajou.

San Marketplace: kopye dosye `custom_components/kay_premium` nan dosye `config/custom_components` Home Assistant la, epi rekòmanse.

## Sèvis pou otomatizasyon

- `kay_premium.mode`: `fim`, `sware`, `domi`, `soti` oswa `off`
- `kay_premium.check`: kontwole kay la touswit

- `kay_premium.run_routine`: fè yon woutin kounye a
- `kay_premium.report`: voye rapò a kounye a

- `kay_premium.ask`: ekri yon demand, resevwa repons lan

## Nouvo nan 0.7.0

Tout yo nan paj **Sistèm**, kat **Fonksyon yo**. Yo etenn toutotan ou pa limen yo.

- **Mòd blakawout:** lè kouran an koupe, sèvè a kontinye sou batri li epi li avèti telefòn yo. Lè kouran an tounen, priz ou chwazi yo limen youn apre lòt. Li bezwen entegrasyon **System Monitor** (batri laptop) oswa **NUT** (UPS). Modèm entènèt la bezwen yon ti UPS pou alèt yo rive.
- **Mak pa w ak rapò PDF:** non, logo ak koulè enstalatè a nan kay la, ak yon rapò PDF pou kliyan an. Kay ki konekte ak sèvè enstalatè a resevwa mak la poukont yo.
- **Jounal sekirite:** alam, pòt, seri, kamera, sonèt ak kouran nan yon sèl lis ou ka fouye. Li kenbe 90 jou, 3000 liy maksimòm, ak 400 dènye foto yo.
- **Pwofil pou chak moun:** chwazi chanm ak bouton chak moun wè. Sa kache bagay nan Kay Premium; li pa yon seri sou Home Assistant.
- **Sonèt entelijan:** foto moun ki sonnen an parèt sou ekran Kay Premium ki louvri yo, sou telefòn, ak sou yon televizyon ki ka montre foto.

## Nouvo nan 0.6.4

- Sèk memwa, pwosesè ak disk yo parèt kèlkeswa lang Home Assistant la.

## Nouvo nan 0.6.3

Tout reglaj yo nan paj **Sistèm**, kat **Fonksyon yo**.

- **Alèt kamera:** yon foto ale sou telefòn chwazi yo lè yon detektè wè mouvman. Foto yo rete nan medya Home Assistant, dosye `kay_premium` (60 dènye yo). Yon IA ka di sa l wè, sèlman si ou chwazi youn.
- **Mòd vakans:** limyè aswè yo chanje chak jou. Li etenn lè yon moun tounen.
- **Dlo, lafimen, gaz:** tout telefòn, tout limyè, ak vàn dlo ou chwazi. Pou gaz, li pa limen ni etenn anyen.
- **Kouran:** pri chak aparèy pa mwa, ak yon alèt lè yon aparèy depase limit ou.
- **Vwa:** mikwo nan ekran an ak mesaj vwa WhatsApp, ak motè vwa ou chwazi nan Home Assistant.
- **Envite:** yon lyen ki fini poukont li. Limyè, priz ak vantilatè sèlman.
- **Enstalatè:** kay kliyan yo voye batri fèb, aparèy ki pa reponn ak mizajou chak 15 minit. Yo pa voye anyen sou moun, pòt, alam oswa kamera.
- **Kopi nan cloud:** voye kopi sekirite Home Assistant yo nan STRG oswa nenpòt sèvis S3. Reglaj li nan Kay Premium > Configure > Cloud. Teste ak yon sèvè S3 tès, poko teste ak yon vrè kont.
- **Lang:** kreyòl, franse, angle, panyòl, papyamentu, olandè. Ou chwazi lang nan premye etap la. Tradiksyon yo nan `i18n.json`.

## Nouvo nan 0.4.0

- **IA:** chwazi yon IA ki deja nan Home Assistant (Google Gemini, Anthropic, OpenAI, Ollama) nan reglaj yo. Li wè sèlman aparèy ou ekspoze nan **Settings > Voice assistants > Expose**. Pa ekspoze seri, pòtay ak alam.
- **WhatsApp:** pa API ofisyèl Meta a. Se nimewo ou otorize yo sèlman ki ka bay lòd. Kay la refize tout apèl Meta pa siyen, ak tout mesaj ki gen plis pase 5 minit.
- Lòd WhatsApp Kay Premium yo pa janm etenn alam nan ni louvri yon pòt.
- Jeton ak kle Meta yo rete nan reglaj Home Assistant. Panèl la pa janm resevwa yo.

## Nouvo nan 0.3.0

- Woutin: yon mòd, limyè yon chanm, oswa yon priz ki mache poukont li selon lè a, jou a, oswa solèy la. Yo nan paj **Sistèm**.
- Rapò chak jou sou telefòn: limyè, alam, pòt ki louvri, batri. Li fèmen toutotan ou pa limen l nan reglaj yo.
- Avètisman «limyè rete limen» an gen yon bouton «Etenn yo».
- Si sèvè a te fèmen lè yon woutin te dwe fèt, woutin nan sote. Li pa fèt an reta.

## Nouvo nan 0.2.0

- Yon gid 4 etap louvri poukont li nan yon nouvo kay: non, chanm, aparèy, alam.
- Alam nan ka limen lè tout moun soti, epi etenn lè yon moun tounen. Li fèmen toutotan ou pa chwazi moun yo nan reglaj yo.
- Mòd tablèt, bouton flèch pou televizyon, foto sou ekran repo a (dosye `foto` nan medya).
- Medyatèk pou aparèy ki genyen l.

«Mwen soti» etenn limyè ak medya, epi li limen alam nan. Li pa janm etenn yon priz ou pa chwazi nan reglaj yo. Kòd alam nan pa janm sere.

Tès sou Home Assistant 2026.12.4. Gen three.js (lisans MIT) ak polis Urbanist (lisans OFL) andedan.
