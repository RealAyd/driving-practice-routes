# Route generation status

Draft practice routes generated from the centre registry. None is published: every route needs Route Review, and none has been driven. Routes are independent practice journeys, never official DVSA or DVA test routes.

288 route libraries (one per centre and vehicle); 2472 drafts ready for review, 799 need investigation, 1049 rejected. 98,857 Mapbox requests logged across all runs since October (Directions and Tilequery together; each API stayed under its free monthly allowance).

| Vehicle | Libraries | Ready | Investigate | Rejected |
| --- | --- | --- | --- | --- |
| car | 195 | 1664 | 540 | 721 |
| motorcycle | 70 | 644 | 171 | 235 |
| lorry | 23 | 164 | 88 | 93 |

Lorry routes cannot be published until the iOS app sends lorry dimensions; motorcycle routes never use motorways.

Ready for Review means every blocking check passed; it is not approval. Needs Investigation means a check needs a person to look (often live roadworks). Rejected drafts are kept for the record and never offered.

| Centre | Vehicle | Id | Start road | Ready | Investigate | Rejected | Basemap | Main reasons (not ready) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aberdeen North | car | `aberdeen-north` | Balgownie Road | 14 | 0 | 1 | yes | Turn, access and direction restrictions (1); Similarity to other routes and self-repetition (1) |
| Aberdeen North | lorry | `aberdeen-north-lorry` | Balgownie Road | 12 | 3 | 0 | yes | Lorry height, width, weight and access limits (2); Forward reconnection after a missed turn (1) |
| Aberdeen South (Cove) | car | `aberdeen-south-cove` | Moss Road | 11 | 1 | 3 | yes | Similarity to other routes and self-repetition (3); Forward reconnection after a missed turn (2) |
| Aberdeen South (Cove) | motorcycle | `aberdeen-south-cove-motorcycle` | Moss Road | 11 | 1 | 3 | yes | Similarity to other routes and self-repetition (3); Forward reconnection after a missed turn (2) |
| Aberfeldy | car | `aberfeldy` | Crieff Road | 2 | 0 | 13 | yes | Turn, access and direction restrictions (13); Similarity to other routes and self-repetition (13) |
| Aberystwyth (Park Avenue) | car | `aberystwyth-park-avenue` | Park Avenue | 4 | 1 | 10 | yes | Similarity to other routes and self-repetition (7); Turn, access and direction restrictions (6) |
| Airdrie | car | `airdrie` | Aitchison Street | 13 | 1 | 1 | yes | Forward reconnection after a missed turn (1); Similarity to other routes and self-repetition (1) |
| Alness | car | `alness` | Fyrish Way | 5 | 1 | 9 | yes | Estimated duration and distance (6); Similarity to other routes and self-repetition (6) |
| Alnwick | car | `alnwick` | Green Batt | 10 | 2 | 3 | yes | Similarity to other routes and self-repetition (3); Forward reconnection after a missed turn (2) |
| Arbroath | car | `arbroath` | Dundee Road | 8 | 1 | 6 | yes | Similarity to other routes and self-repetition (6); Turn, access and direction restrictions (1) |
| Armagh | car | `armagh` | Hamiltonsbawn Road | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Armagh | motorcycle | `armagh-motorcycle` | Hamiltonsbawn Road | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Ashfield | car | `ashfield` |  | 13 | 0 | 2 | yes | Valid for the iOS navigation engine (2); Forward reconnection after a missed turn (1) |
| Atherton (Manchester) | car | `atherton-manchester` | Gibfield Park Avenue | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Atherton (Manchester) | motorcycle | `atherton-manchester-motorcycle` | Gibfield Park Avenue | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Atherton (Manchester) | lorry | `atherton-manchester-lorry` | Gibfield Park Avenue | 10 | 4 | 1 | yes | Closures and roadworks (2); Turn, access and direction restrictions (2) |
| Aylesbury | car | `aylesbury` | Smeaton Close | 9 | 1 | 5 | yes | Similarity to other routes and self-repetition (4); Forward reconnection after a missed turn (1) |
| Aylesbury | motorcycle | `aylesbury-motorcycle` | Smeaton Close | 9 | 1 | 5 | yes | Similarity to other routes and self-repetition (4); Turn, access and direction restrictions (1) |
| Ayr | car | `ayr` | Boundary Road | 11 | 0 | 4 | yes | Valid for the iOS navigation engine (2); Turn, access and direction restrictions (1) |
| Ayr | motorcycle | `ayr-motorcycle` | Boundary Road | 11 | 0 | 4 | yes | Valid for the iOS navigation engine (2); Turn, access and direction restrictions (1) |
| Ballater | car | `ballater` | Anderson Road | 2 | 0 | 13 | yes | Turn, access and direction restrictions (10); Similarity to other routes and self-repetition (9) |
| Ballymena | car | `ballymena` | Pennybridge Roundabout | 15 | 0 | 0 | yes |  |
| Ballymena | motorcycle | `ballymena-motorcycle` | Pennybridge Roundabout | 15 | 0 | 0 | yes |  |
| Balmoral | car | `balmoral` | Balmoral Road | 10 | 1 | 4 | yes | Turn, access and direction restrictions (3); Similarity to other routes and self-repetition (1) |
| Balmoral | lorry | `balmoral-lorry` | Balmoral Road | 13 | 1 | 1 | yes | Forward reconnection after a missed turn (1); Turn, access and direction restrictions (1) |
| Banff | car | `banff` | Castle Street | 11 | 1 | 3 | yes | Similarity to other routes and self-repetition (2); Turn, access and direction restrictions (1) |
| Barnet (London) | car | `barnet-london` | Western Parade | 0 | 10 | 5 | yes | Turn, access and direction restrictions (13); Closures and roadworks (4) |
| Barra | car | `barra` | Main Street | 1 | 0 | 14 | yes | Similarity to other routes and self-repetition (14); Forward reconnection after a missed turn (10) |
| Barrow In Furness | car | `barrow-in-furness` | Ironworks Road | 8 | 1 | 6 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (4) |
| Barrow In Furness | motorcycle | `barrow-in-furness-motorcycle` | Ironworks Road | 8 | 1 | 6 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (4) |
| Basildon | car | `basildon` | Paycocke Road | 9 | 5 | 1 | yes | Closures and roadworks (5); Forward reconnection after a missed turn (2) |
| Basildon | motorcycle | `basildon-motorcycle` | Paycocke Road | 9 | 5 | 1 | yes | Closures and roadworks (5); Forward reconnection after a missed turn (2) |
| Bedford | car | `bedford` | Manton Lane | 6 | 8 | 1 | yes | Closures and roadworks (8); Forward reconnection after a missed turn (2) |
| Bedford | motorcycle | `bedford-motorcycle` | Manton Lane | 9 | 2 | 4 | yes | Valid for the iOS navigation engine (3); Turn, access and direction restrictions (1) |
| Belvedere (London) | car | `belvedere-london` | Woolwich Road | 12 | 2 | 1 | yes | Closures and roadworks (2); Valid for the iOS navigation engine (1) |
| Benbecula Island | car | `benbecula-island` | B892 | 3 | 1 | 11 | yes | Similarity to other routes and self-repetition (7); Mapbox could not build a loop (3) |
| Berwick-On-Tweed | car | `berwick-on-tweed` |  | 8 | 0 | 7 | yes | Similarity to other routes and self-repetition (4); Turn, access and direction restrictions (4) |
| Berwick-On-Tweed | motorcycle | `berwick-on-tweed-motorcycle` |  | 8 | 0 | 7 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (4) |
| Berwick-On-Tweed | lorry | `berwick-on-tweed-lorry` |  | 7 | 1 | 7 | yes | Similarity to other routes and self-repetition (4); Lorry height, width, weight and access limits (2) |
| Birmingham (Garretts Green) | car | `birmingham-garretts-green` | Granby Avenue | 13 | 1 | 1 | yes | Similarity to other routes and self-repetition (1); Closures and roadworks (1) |
| Birmingham (Garretts Green) | motorcycle | `birmingham-garretts-green-motorcycle` | Granby Avenue | 13 | 2 | 0 | yes | Closures and roadworks (1); Forward reconnection after a missed turn (1) |
| Birmingham (Garretts Green) | lorry | `birmingham-garretts-green-lorry` | Granby Avenue | 4 | 6 | 5 | yes | Closures and roadworks (6); Lorry height, width, weight and access limits (5) |
| Birmingham (Kingstanding) | car | `birmingham-kingstanding` | Birdbrook Road | 13 | 0 | 2 | yes | Valid for the iOS navigation engine (2) |
| Birmingham (South Yardley) | car | `birmingham-south-yardley` | Clay Lane | 9 | 5 | 1 | yes | Closures and roadworks (5); Valid for the iOS navigation engine (1) |
| Bishopbriggs | car | `bishopbriggs` | Crosshill Road | 11 | 3 | 1 | yes | Forward reconnection after a missed turn (3); Similarity to other routes and self-repetition (1) |
| Bishops Stortford | car | `bishops-stortford` | South Road | 8 | 6 | 1 | yes | Closures and roadworks (6); Similarity to other routes and self-repetition (1) |
| Blackburn with Darwen | car | `blackburn-with-darwen` | Commercial Road | 8 | 2 | 5 | yes | Similarity to other routes and self-repetition (4); Turn, access and direction restrictions (2) |
| Blackburn with Darwen | motorcycle | `blackburn-with-darwen-motorcycle` | Commercial Road | 9 | 2 | 4 | yes | Similarity to other routes and self-repetition (3); Closures and roadworks (2) |
| Blackpool | car | `blackpool` | Avroe Crescent | 8 | 6 | 1 | yes | Closures and roadworks (5); Turn, access and direction restrictions (1) |
| Blackpool | motorcycle | `blackpool-motorcycle` | Avroe Crescent | 9 | 3 | 3 | yes | Closures and roadworks (3); Similarity to other routes and self-repetition (2) |
| Bletchley | car | `bletchley` | Wilton Avenue | 13 | 1 | 1 | yes | Forward reconnection after a missed turn (1); Similarity to other routes and self-repetition (1) |
| Bletchley | motorcycle | `bletchley-motorcycle` | Wilton Avenue | 12 | 2 | 1 | yes | Forward reconnection after a missed turn (2); Valid for the iOS navigation engine (1) |
| Blyth | car | `blyth` | Plessey Road | 3 | 1 | 11 | yes | Estimated duration and distance (8); Similarity to other routes and self-repetition (8) |
| Bodmin | car | `bodmin` | Beatrice Road | 8 | 2 | 5 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (2) |
| Bodmin | motorcycle | `bodmin-motorcycle` | Beatrice Road | 13 | 0 | 2 | yes | Similarity to other routes and self-repetition (2) |
| Bolton (Manchester) | car | `bolton-manchester` | Weston Street | 6 | 9 | 0 | yes | Closures and roadworks (9) |
| Borehamwood (London) | car | `borehamwood-london` | Stirling Way | 7 | 3 | 5 | yes | Similarity to other routes and self-repetition (2); Closures and roadworks (2) |
| Boston | car | `boston` | Redstone Road | 13 | 0 | 2 | yes | Similarity to other routes and self-repetition (1); Valid for the iOS navigation engine (1) |
| Boston | motorcycle | `boston-motorcycle` | Redstone Road | 13 | 0 | 2 | yes | Similarity to other routes and self-repetition (1); Valid for the iOS navigation engine (1) |
| Bradford (Heaton) | car | `bradford-heaton` | Farfield Street | 9 | 5 | 1 | yes | Closures and roadworks (5); Valid for the iOS navigation engine (1) |
| Bradford (Thornbury) | car | `bradford-thornbury` | The Courtyard | 0 | 4 | 11 | yes | Turn, access and direction restrictions (15); Similarity to other routes and self-repetition (1) |
| Bradford (Thornbury) | motorcycle | `bradford-thornbury-motorcycle` | The Courtyard | 0 | 4 | 11 | yes | Turn, access and direction restrictions (15); Similarity to other routes and self-repetition (1) |
| Bredbury (Manchester) | car | `bredbury-manchester` | Lingard Lane | 6 | 0 | 9 | yes | Similarity to other routes and self-repetition (6); Turn, access and direction restrictions (3) |
| Bredbury (Manchester) | motorcycle | `bredbury-manchester-motorcycle` | Lingard Lane | 10 | 1 | 4 | yes | Valid for the iOS navigation engine (2); Similarity to other routes and self-repetition (2) |
| Bredbury (Manchester) | lorry | `bredbury-manchester-lorry` | Lingard Lane | 7 | 8 | 0 | yes | Closures and roadworks (8); Forward reconnection after a missed turn (2) |
| Brentwood | car | `brentwood` | Warley Hill | 6 | 5 | 4 | yes | Closures and roadworks (4); Turn, access and direction restrictions (3) |
| Bristol (Avonmouth) | car | `bristol-avonmouth` | Merebank Road | 3 | 3 | 9 | yes | Similarity to other routes and self-repetition (8); Closures and roadworks (3) |
| Bromley (London) | car | `bromley-london` | Burnt Ash Lane | 12 | 3 | 0 | yes | Closures and roadworks (3) |
| Burton on Trent | car | `burton-on-trent` | Nicholson Way | 8 | 4 | 3 | yes | Forward reconnection after a missed turn (5); Similarity to other routes and self-repetition (2) |
| Burton on Trent | motorcycle | `burton-on-trent-motorcycle` | Nicholson Way | 9 | 4 | 2 | yes | Forward reconnection after a missed turn (5); Similarity to other routes and self-repetition (1) |
| Bury St Edmunds | car | `bury-st-edmunds` | St Andrews Street North | 15 | 0 | 0 | yes |  |
| Bury St Edmunds | motorcycle | `bury-st-edmunds-motorcycle` | St Andrews Street North | 15 | 0 | 0 | yes |  |
| Buxton | car | `buxton` | Green Lane | 5 | 2 | 8 | yes | Turn, access and direction restrictions (8); Similarity to other routes and self-repetition (3) |
| Callander | car | `callander` | Bridge Street | 0 | 0 | 15 | yes | Similarity to other routes and self-repetition (15); Turn, access and direction restrictions (8) |
| Camborne | car | `camborne` | Station Road | 13 | 2 | 0 | yes | Forward reconnection after a missed turn (2) |
| Cambridge (Brookmount Court) | car | `cambridge-brookmount-court` | Kirkwood Road | 6 | 6 | 3 | yes | Closures and roadworks (5); Similarity to other routes and self-repetition (3) |
| Campbeltown | car | `campbeltown` | Hall Street | 0 | 0 | 15 | yes | Turn, access and direction restrictions (15); Similarity to other routes and self-repetition (8) |
| Cardiff (Llanishen) | car | `cardiff-llanishen` | Lambourne Crescent | 12 | 0 | 3 | yes | Valid for the iOS navigation engine (2); Similarity to other routes and self-repetition (1) |
| Carlisle | car | `carlisle` | Port Road | 13 | 2 | 0 | yes | Forward reconnection after a missed turn (2) |
| Carlisle | motorcycle | `carlisle-motorcycle` | Port Road | 13 | 2 | 0 | yes | Forward reconnection after a missed turn (2) |
| Carlisle LGV (Cars) | car | `carlisle-lgv-cars` | Parkhill Road | 13 | 0 | 2 | yes | Similarity to other routes and self-repetition (2) |
| Carlisle LGV (Cars) | lorry | `carlisle-lgv-cars-lorry` | Parkhill Road | 10 | 2 | 3 | yes | Lorry height, width, weight and access limits (2); Forward reconnection after a missed turn (2) |
| Chadderton | car | `chadderton` | Broadgate | 12 | 2 | 1 | yes | Closures and roadworks (2); Valid for the iOS navigation engine (1) |
| Cheetham Hill (Manchester) | car | `cheetham-hill-manchester` | Alderglen Road | 9 | 1 | 5 | yes | Valid for the iOS navigation engine (4); Turn, access and direction restrictions (2) |
| Chelmsford | car | `chelmsford` | Cromar Way | 11 | 2 | 2 | yes | Closures and roadworks (2); Similarity to other routes and self-repetition (1) |
| Chelmsford | lorry | `chelmsford-lorry` | Cromar Way | 4 | 6 | 5 | yes | Lorry height, width, weight and access limits (8); Closures and roadworks (6) |
| Chertsey (London) | car | `chertsey-london` | Hanworth Lane | 6 | 7 | 2 | yes | Closures and roadworks (7); Similarity to other routes and self-repetition (2) |
| Chester | car | `chester` | Chester Gates | 9 | 2 | 4 | yes | Forward reconnection after a missed turn (2); Similarity to other routes and self-repetition (2) |
| Chester | motorcycle | `chester-motorcycle` | Chester Gates | 9 | 2 | 4 | yes | Forward reconnection after a missed turn (2); Similarity to other routes and self-repetition (2) |
| Chesterfield | car | `chesterfield` | Sheffield Road | 14 | 0 | 1 | yes | Similarity to other routes and self-repetition (1) |
| Chesterfield | motorcycle | `chesterfield-motorcycle` | Sheffield Road | 14 | 0 | 1 | yes | Similarity to other routes and self-repetition (1) |
| Chichester | car | `chichester` | City Fields Way | 12 | 3 | 0 | yes | Forward reconnection after a missed turn (3) |
| Chingford (London) | car | `chingford-london` | Station Road | 5 | 6 | 4 | yes | Closures and roadworks (6); Turn, access and direction restrictions (3) |
| Chorley | car | `chorley` | Rossall Road | 10 | 2 | 3 | yes | Similarity to other routes and self-repetition (2); Forward reconnection after a missed turn (2) |
| Clacton-on-Sea | car | `clacton-on-sea` | A133 | 4 | 5 | 6 | yes | Similarity to other routes and self-repetition (6); Closures and roadworks (5) |
| Colchester | car | `colchester` | Grange Way | 8 | 5 | 2 | yes | Closures and roadworks (5); Similarity to other routes and self-repetition (2) |
| Coleraine | car | `coleraine` | Gateside Road | 14 | 1 | 0 | yes | Turn, access and direction restrictions (1) |
| Coleraine | motorcycle | `coleraine-motorcycle` | Gateside Road | 14 | 1 | 0 | yes | Turn, access and direction restrictions (1) |
| Coleraine | lorry | `coleraine-lorry` | Gateside Road | 14 | 0 | 1 | yes | Estimated duration and distance (1) |
| Coventry | car | `coventry` | Bayton Road | 12 | 2 | 1 | yes | Forward reconnection after a missed turn (1); Closures and roadworks (1) |
| Craigavon | car | `craigavon` | Divinity Drive | 6 | 2 | 7 | yes | Similarity to other routes and self-repetition (7); Forward reconnection after a missed turn (2) |
| Craigavon | motorcycle | `craigavon-motorcycle` | Divinity Drive | 6 | 2 | 7 | yes | Similarity to other routes and self-repetition (7); Forward reconnection after a missed turn (2) |
| Craigavon | lorry | `craigavon-lorry` | Divinity Drive | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Crewe | car | `crewe` | Nile Street | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Crieff | car | `crieff` | Broich Road | 13 | 1 | 1 | yes | Forward reconnection after a missed turn (1); Turn, access and direction restrictions (1) |
| Cumnock | car | `cumnock` | Hall Terrace | 15 | 0 | 0 | yes |  |
| Darlington | car | `darlington` | Yarm Road | 9 | 1 | 5 | yes | Similarity to other routes and self-repetition (4); Turn, access and direction restrictions (1) |
| Darlington | motorcycle | `darlington-motorcycle` | Yarm Road | 9 | 1 | 5 | yes | Similarity to other routes and self-repetition (4); Turn, access and direction restrictions (1) |
| Darlington | lorry | `darlington-lorry` | Yarm Road | 7 | 1 | 7 | yes | Lorry height, width, weight and access limits (7); Forward reconnection after a missed turn (1) |
| Derby (Alvaston) | car | `derby-alvaston` | Belmore Way | 3 | 6 | 6 | yes | Closures and roadworks (4); Forward reconnection after a missed turn (4) |
| Downpatrick | car | `downpatrick` | Cloonagh Road | 15 | 0 | 0 | yes |  |
| Downpatrick | motorcycle | `downpatrick-motorcycle` | Cloonagh Road | 15 | 0 | 0 | yes |  |
| Dudley | car | `dudley` | Third Avenue | 10 | 0 | 5 | yes | Valid for the iOS navigation engine (3); Similarity to other routes and self-repetition (2) |
| Dumbarton | car | `dumbarton` | Strathleven Drive | 5 | 2 | 8 | yes | Similarity to other routes and self-repetition (6); Forward reconnection after a missed turn (4) |
| Dumfries | car | `dumfries` | Brooms Road | 12 | 2 | 1 | yes | Closures and roadworks (1); Similarity to other routes and self-repetition (1) |
| Dumfries | motorcycle | `dumfries-motorcycle` | Brooms Road | 12 | 2 | 1 | yes | Closures and roadworks (1); Similarity to other routes and self-repetition (1) |
| Dundee | car | `dundee` | Kilspindie Place | 14 | 0 | 1 | yes | Turn, access and direction restrictions (1) |
| Dundee | motorcycle | `dundee-motorcycle` | Kilspindie Place | 14 | 0 | 1 | yes | Turn, access and direction restrictions (1) |
| Dunfermline (Vine) | car | `dunfermline-vine` | Garvock Hill | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Duns | car | `duns` | Newtown Street | 11 | 1 | 3 | yes | Turn, access and direction restrictions (2); Similarity to other routes and self-repetition (1) |
| Durham | car | `durham` | St. John's Road | 6 | 2 | 7 | yes | Similarity to other routes and self-repetition (7); Turn, access and direction restrictions (4) |
| East Kilbride | car | `east-kilbride` | Calderwood Road | 11 | 2 | 2 | yes | Forward reconnection after a missed turn (2); Similarity to other routes and self-repetition (2) |
| Edinburgh (Currie) | car | `edinburgh-currie` | Bryce Road | 8 | 3 | 4 | yes | Similarity to other routes and self-repetition (4); Closures and roadworks (3) |
| Edinburgh (Musselburgh) | car | `edinburgh-musselburgh` | Newhailes Road | 12 | 1 | 2 | yes | Similarity to other routes and self-repetition (2); Forward reconnection after a missed turn (1) |
| Edinburgh (Musselburgh) | motorcycle | `edinburgh-musselburgh-motorcycle` | Newhailes Road | 12 | 1 | 2 | yes | Similarity to other routes and self-repetition (2); Forward reconnection after a missed turn (1) |
| Elgin | car | `elgin` | Trinity Road | 11 | 2 | 2 | yes | Closures and roadworks (2); Similarity to other routes and self-repetition (2) |
| Enfield (Brancroft Way) | lorry | `enfield-brancroft-way-lorry` | Brancroft Way | 4 | 9 | 2 | yes | Closures and roadworks (9); Lorry height, width, weight and access limits (1) |
| Enfield (Innova Business Park) | car | `enfield-innova-business-park` | Solar Way | 7 | 0 | 8 | yes | Similarity to other routes and self-repetition (5); Valid for the iOS navigation engine (2) |
| Enfield (Innova Business Park) | motorcycle | `enfield-innova-business-park-motorcycle` | Solar Way | 9 | 2 | 4 | yes | Similarity to other routes and self-repetition (4); Closures and roadworks (2) |
| Enniskillen | car | `enniskillen` | Coa Road | 11 | 0 | 4 | yes | Turn, access and direction restrictions (2); Similarity to other routes and self-repetition (2) |
| Enniskillen | motorcycle | `enniskillen-motorcycle` | Coa Road | 10 | 0 | 5 | yes | Similarity to other routes and self-repetition (3); Turn, access and direction restrictions (2) |
| Erith (London) | car | `erith-london` | Crabtree Manorway North | 4 | 0 | 11 | yes | Estimated duration and distance (10); Similarity to other routes and self-repetition (8) |
| Erith (London) | motorcycle | `erith-london-motorcycle` | Crabtree Manorway North | 4 | 0 | 11 | yes | Turn, access and direction restrictions (9); Estimated duration and distance (8) |
| Farnborough | car | `farnborough` | Hercules Way | 5 | 8 | 2 | yes | Closures and roadworks (8); Forward reconnection after a missed turn (3) |
| Farnborough | motorcycle | `farnborough-motorcycle` | Hercules Way | 5 | 8 | 2 | yes | Closures and roadworks (8); Forward reconnection after a missed turn (3) |
| Forfar | car | `forfar` | New Road | 11 | 1 | 3 | yes | Turn, access and direction restrictions (2); Similarity to other routes and self-repetition (2) |
| Fort William | car | `fort-william` | Camanachd Crescent | 0 | 0 | 15 | yes | Similarity to other routes and self-repetition (12); Turn, access and direction restrictions (8) |
| Fraserburgh | car | `fraserburgh` | Harbour Road | 6 | 2 | 7 | yes | Similarity to other routes and self-repetition (3); Mapbox could not build a loop (3) |
| Gateshead | car | `gateshead` | Waterside Drive | 6 | 9 | 0 | yes | Closures and roadworks (9); Forward reconnection after a missed turn (1) |
| Gateshead | motorcycle | `gateshead-motorcycle` | Waterside Drive | 3 | 11 | 1 | no | Closures and roadworks (9); Forward reconnection after a missed turn (3) |
| Gillingham | car | `gillingham` | Courteney Road | 10 | 5 | 0 | yes | Closures and roadworks (5) |
| Gillingham | motorcycle | `gillingham-motorcycle` | Courteney Road | 10 | 5 | 0 | yes | Closures and roadworks (5) |
| Glasgow (Anniesland) | car | `glasgow-anniesland` | Anniesland Road | 7 | 5 | 3 | yes | Turn, access and direction restrictions (6); Similarity to other routes and self-repetition (2) |
| Glasgow (Baillieston) | car | `glasgow-baillieston` | Springhill Parkway | 8 | 3 | 4 | yes | Forward reconnection after a missed turn (3); Turn, access and direction restrictions (2) |
| Goodmayes (London) | car | `goodmayes-london` | Goodmayes Road | 11 | 4 | 0 | yes | Forward reconnection after a missed turn (2); Closures and roadworks (2) |
| Gosforth | car | `gosforth` | Sandy Lane | 11 | 1 | 3 | yes | Forward reconnection after a missed turn (1); Similarity to other routes and self-repetition (1) |
| Gosforth | lorry | `gosforth-lorry` | Sandy Lane | 7 | 8 | 0 | yes | Closures and roadworks (7); Forward reconnection after a missed turn (1) |
| Grantham (Somerby) | car | `grantham-somerby` | A52 | 10 | 3 | 2 | yes | Closures and roadworks (3); Similarity to other routes and self-repetition (2) |
| Grantham (Somerby) | motorcycle | `grantham-somerby-motorcycle` | A52 | 10 | 3 | 2 | yes | Closures and roadworks (3); Similarity to other routes and self-repetition (2) |
| Greenford (Horsenden Lane) | car | `greenford-horsenden-lane` | Horsenden Lane North | 6 | 5 | 4 | yes | Closures and roadworks (3); Forward reconnection after a missed turn (2) |
| Greenham | motorcycle | `greenham-motorcycle` | Buckner-Croke Way | 6 | 2 | 7 | yes | Similarity to other routes and self-repetition (7); Closures and roadworks (2) |
| Greenham | lorry | `greenham-lorry` | Buckner-Croke Way | 4 | 3 | 8 | yes | Lorry height, width, weight and access limits (7); Closures and roadworks (2) |
| Greenock | car | `greenock` | Union Street | 7 | 0 | 8 | yes | Similarity to other routes and self-repetition (6); Turn, access and direction restrictions (2) |
| Grimsby Coldwater | car | `grimsby-coldwater` | Estate Road No 1 | 5 | 5 | 5 | yes | Similarity to other routes and self-repetition (4); Closures and roadworks (3) |
| Guildford | car | `guildford` | Moorfield Road | 6 | 8 | 1 | yes | Closures and roadworks (8); Valid for the iOS navigation engine (1) |
| Guildford | lorry | `guildford-lorry` | Moorfield Road | 3 | 9 | 3 | yes | Closures and roadworks (9); Lorry height, width, weight and access limits (3) |
| Hartlepool | car | `hartlepool` | Mainsforth Terrace | 6 | 0 | 9 | yes | Similarity to other routes and self-repetition (6); Turn, access and direction restrictions (2) |
| Hendon (London) | car | `hendon-london` | Aviation Drive | 12 | 3 | 0 | yes | Closures and roadworks (3) |
| Herne Bay | car | `herne-bay` | Margate Road | 7 | 3 | 5 | yes | Similarity to other routes and self-repetition (4); Closures and roadworks (3) |
| Herne Bay | motorcycle | `herne-bay-motorcycle` | Margate Road | 5 | 7 | 3 | yes | Closures and roadworks (7); Turn, access and direction restrictions (2) |
| Hexham | car | `hexham` | Haugh Lane | 10 | 0 | 5 | yes | Turn, access and direction restrictions (3); Similarity to other routes and self-repetition (2) |
| Heysham | car | `heysham` | Penrod Way | 5 | 0 | 10 | yes | Similarity to other routes and self-repetition (7); Turn, access and direction restrictions (5) |
| Heysham | motorcycle | `heysham-motorcycle` | Penrod Way | 5 | 0 | 10 | yes | Similarity to other routes and self-repetition (7); Turn, access and direction restrictions (5) |
| Hinckley | car | `hinckley` | Brookside | 10 | 3 | 2 | yes | Forward reconnection after a missed turn (3); Similarity to other routes and self-repetition (1) |
| Hornchurch (London) | car | `hornchurch-london` | Station Lane | 8 | 6 | 1 | yes | Closures and roadworks (6); Similarity to other routes and self-repetition (1) |
| Huddersfield | car | `huddersfield` | Chestnut Street | 8 | 6 | 1 | yes | Closures and roadworks (5); Similarity to other routes and self-repetition (1) |
| Hull | car | `hull` | Clough Road | 12 | 3 | 0 | yes | Forward reconnection after a missed turn (2); Closures and roadworks (1) |
| Hull | motorcycle | `hull-motorcycle` | Clough Road | 13 | 2 | 0 | yes | Forward reconnection after a missed turn (2) |
| Hydebank | car | `hydebank` | Hospital Road | 14 | 0 | 1 | yes | Turn, access and direction restrictions (1) |
| Hydebank | motorcycle | `hydebank-motorcycle` | Hospital Road | 13 | 1 | 1 | yes | Turn, access and direction restrictions (1); Forward reconnection after a missed turn (1) |
| Inverness (Seafield Road) | lorry | `inverness-seafield-road-lorry` | Seafield Road | 2 | 2 | 11 | yes | Turn, access and direction restrictions (9); Lorry height, width, weight and access limits (7) |
| Ipswich | car | `ipswich` | Wentworth Road | 10 | 3 | 2 | yes | Forward reconnection after a missed turn (3); Similarity to other routes and self-repetition (2) |
| Ipswich | motorcycle | `ipswich-motorcycle` | Wentworth Road | 10 | 3 | 2 | yes | Forward reconnection after a missed turn (3); Similarity to other routes and self-repetition (2) |
| Ipswich | lorry | `ipswich-lorry` | Wentworth Road | 1 | 1 | 13 | yes | Turn, access and direction restrictions (13); Similarity to other routes and self-repetition (2) |
| Isleworth (Fleming Way) | car | `isleworth-fleming-way` | Fleming Way | 6 | 5 | 4 | yes | Closures and roadworks (5); Turn, access and direction restrictions (2) |
| Kendal (Oxenholme Road) | car | `kendal-oxenholme-road` | Oxenholme Road | 10 | 5 | 0 | yes | Closures and roadworks (3); Forward reconnection after a missed turn (2) |
| Kettering | car | `kettering` | Orion Way | 13 | 1 | 1 | yes | Similarity to other routes and self-repetition (1); Forward reconnection after a missed turn (1) |
| Kettering | motorcycle | `kettering-motorcycle` | Orion Way | 13 | 1 | 1 | yes | Similarity to other routes and self-repetition (1); Closures and roadworks (1) |
| Kings Lynn | car | `kings-lynn` | Rollesby Road | 10 | 0 | 5 | yes | Similarity to other routes and self-repetition (5) |
| Kings Lynn | motorcycle | `kings-lynn-motorcycle` | Rollesby Road | 7 | 1 | 7 | yes | Similarity to other routes and self-repetition (7); Forward reconnection after a missed turn (1) |
| Knaresborough | car | `knaresborough` | Grimbald Crag Close | 5 | 6 | 4 | yes | Closures and roadworks (6); Similarity to other routes and self-repetition (3) |
| Knaresborough | motorcycle | `knaresborough-motorcycle` | Grimbald Crag Close | 5 | 6 | 4 | yes | Closures and roadworks (6); Similarity to other routes and self-repetition (3) |
| Larne | car | `larne` | Ballyboley Road | 13 | 1 | 1 | yes | Forward reconnection after a missed turn (1); Turn, access and direction restrictions (1) |
| Larne | motorcycle | `larne-motorcycle` | Ballyboley Road | 13 | 1 | 1 | yes | Turn, access and direction restrictions (1); Forward reconnection after a missed turn (1) |
| Leeds (The Old Fire Station) | car | `leeds-the-old-fire-station` | Gipton Approach | 2 | 10 | 3 | yes | Turn, access and direction restrictions (11); Closures and roadworks (4) |
| Leicester (Cannock Street) | car | `leicester-cannock-street` | Cannock Street | 11 | 2 | 2 | yes | Forward reconnection after a missed turn (2); Similarity to other routes and self-repetition (1) |
| Leicester (Cannock Street) | lorry | `leicester-cannock-street-lorry` | Cannock Street | 7 | 0 | 8 | yes | Lorry height, width, weight and access limits (8) |
| Leicester (Wigston) | car | `leicester-wigston` | Tigers Road | 9 | 1 | 5 | yes | Turn, access and direction restrictions (3); Similarity to other routes and self-repetition (2) |
| Leicester (Wigston) | motorcycle | `leicester-wigston-motorcycle` | Tigers Road | 9 | 2 | 4 | yes | Forward reconnection after a missed turn (2); Similarity to other routes and self-repetition (2) |
| Leighton Buzzard (Stanbridge Road) | car | `leighton-buzzard-stanbridge-road` | Leighton Road | 11 | 2 | 2 | yes | Forward reconnection after a missed turn (2); Similarity to other routes and self-repetition (2) |
| Leighton Buzzard (Stanbridge Road) | lorry | `leighton-buzzard-stanbridge-road-lorry` | Leighton Road | 5 | 3 | 7 | yes | Lorry height, width, weight and access limits (7); Closures and roadworks (2) |
| Letchworth | car | `letchworth` | Jackmans Place | 10 | 4 | 1 | yes | Closures and roadworks (4); Valid for the iOS navigation engine (1) |
| Letchworth | motorcycle | `letchworth-motorcycle` | Jackmans Place | 10 | 4 | 1 | yes | Closures and roadworks (4); Turn, access and direction restrictions (1) |
| Lincoln | car | `lincoln` | Earlsfield Close | 8 | 6 | 1 | yes | Closures and roadworks (6); Similarity to other routes and self-repetition (1) |
| Lincoln | motorcycle | `lincoln-motorcycle` | Earlsfield Close | 8 | 6 | 1 | yes | Closures and roadworks (6); Similarity to other routes and self-repetition (1) |
| Lisburn | car | `lisburn` | Enterprise Crescent | 13 | 2 | 0 | yes | Forward reconnection after a missed turn (2) |
| Lisburn | motorcycle | `lisburn-motorcycle` | Enterprise Crescent | 13 | 2 | 0 | yes | Forward reconnection after a missed turn (2) |
| Loughborough | car | `loughborough` | Gordon Road | 12 | 2 | 1 | yes | Closures and roadworks (2); Valid for the iOS navigation engine (1) |
| Loughton (London) | car | `loughton-london` | High Road | 6 | 6 | 3 | yes | Closures and roadworks (5); Similarity to other routes and self-repetition (3) |
| Louth | car | `louth` | Wood Lane | 8 | 4 | 3 | yes | Turn, access and direction restrictions (6); Forward reconnection after a missed turn (1) |
| Lowestoft(Mobbs Way) | car | `lowestoft-mobbs-way` | Mobbs Way | 5 | 3 | 7 | yes | Similarity to other routes and self-repetition (5); Estimated duration and distance (3) |
| Lowestoft(Mobbs Way) | motorcycle | `lowestoft-mobbs-way-motorcycle` | Mobbs Way | 5 | 3 | 7 | yes | Similarity to other routes and self-repetition (5); Estimated duration and distance (3) |
| Luton | car | `luton` | Adelaide Street | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Macclesfield | car | `macclesfield` | Green Street | 12 | 3 | 0 | yes | Closures and roadworks (2); Forward reconnection after a missed turn (1) |
| Macclesfield | motorcycle | `macclesfield-motorcycle` | Green Street | 12 | 3 | 0 | yes | Closures and roadworks (2); Forward reconnection after a missed turn (1) |
| Melton Mowbray | car | `melton-mowbray` | Nottingham Road | 12 | 3 | 0 | yes | Closures and roadworks (3) |
| Middlesbrough | car | `middlesbrough` | Maxwell Road | 7 | 3 | 5 | yes | Forward reconnection after a missed turn (4); Estimated duration and distance (2) |
| Mill Hill (London) | car | `mill-hill-london` | Bunn's Lane | 11 | 3 | 1 | yes | Closures and roadworks (3); Valid for the iOS navigation engine (1) |
| Mitcham (London) | car | `mitcham-london` | Red House Road | 0 | 13 | 2 | yes | Closures and roadworks (13); Forward reconnection after a missed turn (2) |
| Mitcham (London) | motorcycle | `mitcham-london-motorcycle` | Red House Road | 0 | 13 | 2 | yes | Closures and roadworks (13); Forward reconnection after a missed turn (2) |
| Morden (London) | car | `morden-london` | Tudor Drive | 8 | 5 | 2 | yes | Closures and roadworks (4); Forward reconnection after a missed turn (2) |
| Nelson | car | `nelson` | Commercial Road | 14 | 0 | 1 | yes | Valid for the iOS navigation engine (1) |
| Newry | car | `newry` | Rathfriland Road | 15 | 0 | 0 | yes |  |
| Newry | motorcycle | `newry-motorcycle` | Rathfriland Road | 15 | 0 | 0 | yes |  |
| Newtownards | car | `newtownards` | Jubilee Road | 0 | 0 | 15 | yes | Turn, access and direction restrictions (15); Similarity to other routes and self-repetition (3) |
| Newtownards | motorcycle | `newtownards-motorcycle` | Jubilee Road | 0 | 0 | 15 | yes | Turn, access and direction restrictions (15); Valid for the iOS navigation engine (1) |
| Norris Green (Liverpool) | car | `norris-green-liverpool` | Falklands Approach | 9 | 4 | 2 | yes | Forward reconnection after a missed turn (4); Valid for the iOS navigation engine (2) |
| Northampton | car | `northampton` | Gladstone Road | 11 | 0 | 4 | yes | Valid for the iOS navigation engine (3); Similarity to other routes and self-repetition (1) |
| Northwich | car | `northwich` | Felix Road | 13 | 0 | 2 | yes | Similarity to other routes and self-repetition (2) |
| Norwich (Jupiter Road) | lorry | `norwich-jupiter-road-lorry` | Jupiter Road | 9 | 4 | 2 | yes | Closures and roadworks (3); Lorry height, width, weight and access limits (2) |
| Norwich (Peachman Way) | car | `norwich-peachman-way` | Peachman Way | 9 | 2 | 4 | yes | Similarity to other routes and self-repetition (3); Forward reconnection after a missed turn (2) |
| Norwich (Peachman Way) | motorcycle | `norwich-peachman-way-motorcycle` | Peachman Way | 11 | 3 | 1 | yes | Forward reconnection after a missed turn (3); Similarity to other routes and self-repetition (1) |
| Nottingham (Chilwell) | car | `nottingham-chilwell` | Eldon Road | 5 | 1 | 9 | yes | Estimated duration and distance (8); Similarity to other routes and self-repetition (5) |
| Nottingham (Colwick) | car | `nottingham-colwick` | Private Road No. 5 | 3 | 2 | 10 | yes | Similarity to other routes and self-repetition (9); Forward reconnection after a missed turn (6) |
| Nottingham (Colwick) | motorcycle | `nottingham-colwick-motorcycle` | Private Road No. 5 | 3 | 2 | 10 | yes | Similarity to other routes and self-repetition (9); Forward reconnection after a missed turn (6) |
| Oxford (Cowley) | car | `oxford-cowley` | James Wolfe Road | 2 | 9 | 4 | yes | Closures and roadworks (7); Forward reconnection after a missed turn (3) |
| Paisley | car | `paisley` | West Avenue | 10 | 1 | 4 | yes | Similarity to other routes and self-repetition (2); Forward reconnection after a missed turn (1) |
| Pembroke Dock | car | `pembroke-dock` | Admiralty Way | 3 | 0 | 12 | yes | Similarity to other routes and self-repetition (11); Turn, access and direction restrictions (3) |
| Pembroke Dock | motorcycle | `pembroke-dock-motorcycle` | Admiralty Way | 3 | 1 | 11 | yes | Similarity to other routes and self-repetition (11); Turn, access and direction restrictions (3) |
| Peterborough | car | `peterborough` | Second Drove | 5 | 2 | 8 | yes | Similarity to other routes and self-repetition (5); Valid for the iOS navigation engine (3) |
| Peterborough | motorcycle | `peterborough-motorcycle` | Second Drove | 4 | 2 | 9 | yes | Similarity to other routes and self-repetition (7); Turn, access and direction restrictions (3) |
| Pinner (London) | car | `pinner-london` | Tolcarne Drive | 1 | 12 | 2 | yes | Closures and roadworks (12); Similarity to other routes and self-repetition (2) |
| Plymouth | car | `plymouth` | Ernesettle Lane | 2 | 1 | 12 | yes | Estimated duration and distance (8); Turn, access and direction restrictions (8) |
| Plymouth | motorcycle | `plymouth-motorcycle` | Ernesettle Lane | 0 | 3 | 12 | yes | Turn, access and direction restrictions (10); Estimated duration and distance (7) |
| Pontefract | car | `pontefract` | Whistler Drive | 8 | 4 | 3 | yes | Closures and roadworks (4); Valid for the iOS navigation engine (1) |
| Preston | car | `preston` | Chain Caul Road | 6 | 4 | 5 | yes | Forward reconnection after a missed turn (5); Turn, access and direction restrictions (4) |
| Reading | car | `reading` | Imperial Way | 7 | 5 | 3 | yes | Closures and roadworks (5); Forward reconnection after a missed turn (2) |
| Rochdale (Manchester) | car | `rochdale-manchester` | Moss Bridge Road | 9 | 5 | 1 | yes | Closures and roadworks (3); Forward reconnection after a missed turn (2) |
| Rotherham | car | `rotherham` | Mangham Way | 15 | 0 | 0 | yes |  |
| Rotherham | motorcycle | `rotherham-motorcycle` | Mangham Way | 15 | 0 | 0 | yes |  |
| Sale (Manchester) | car | `sale-manchester` | Poplar Grove | 6 | 4 | 5 | yes | Closures and roadworks (4); Valid for the iOS navigation engine (4) |
| Salisbury | car | `salisbury` | Rougemont Close | 9 | 1 | 5 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (3) |
| Salisbury | motorcycle | `salisbury-motorcycle` | Rougemont Close | 9 | 1 | 5 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (3) |
| Sheffield (Handsworth) | car | `sheffield-handsworth` | Orgreave Way | 10 | 4 | 1 | yes | Closures and roadworks (3); Forward reconnection after a missed turn (1) |
| Sheffield (Handsworth) | lorry | `sheffield-handsworth-lorry` | Orgreave Way | 10 | 5 | 0 | yes | Closures and roadworks (5) |
| Sheffield (Middlewood Road) | car | `sheffield-middlewood-road` | Middlewood Road | 8 | 6 | 1 | yes | Closures and roadworks (6); Valid for the iOS navigation engine (1) |
| Sidcup (London) | car | `sidcup-london` | Maidstone Road | 7 | 6 | 2 | yes | Closures and roadworks (4); Forward reconnection after a missed turn (2) |
| Skegness | car | `skegness` | A52 | 8 | 0 | 7 | yes | Similarity to other routes and self-repetition (6); Turn, access and direction restrictions (4) |
| Slough (London) | car | `slough-london` | Waterside Drive | 11 | 3 | 1 | yes | Closures and roadworks (2); Forward reconnection after a missed turn (1) |
| Southall (London) | car | `southall-london` | Allenby Road | 5 | 6 | 4 | yes | Closures and roadworks (4); Turn, access and direction restrictions (3) |
| Southampton (Maybush) | car | `southampton-maybush` | Green Lane | 9 | 2 | 4 | yes | Similarity to other routes and self-repetition (3); Closures and roadworks (2) |
| Southend-on-Sea | car | `southend-on-sea` | Penhurst Avenue | 3 | 11 | 1 | yes | Closures and roadworks (11); Turn, access and direction restrictions (1) |
| Southport (Liverpool) | car | `southport-liverpool` | A570 | 9 | 3 | 3 | yes | Closures and roadworks (3); Similarity to other routes and self-repetition (2) |
| Southport (Liverpool) | motorcycle | `southport-liverpool-motorcycle` | A570 | 9 | 3 | 3 | yes | Closures and roadworks (3); Similarity to other routes and self-repetition (2) |
| Speke (Liverpool) | car | `speke-liverpool` | Banks Road | 8 | 1 | 6 | yes | Similarity to other routes and self-repetition (2); Estimated duration and distance (2) |
| St Albans | car | `st-albans` | Bricket Road | 10 | 1 | 4 | yes | Turn, access and direction restrictions (2); Similarity to other routes and self-repetition (1) |
| St Helens (Liverpool) | car | `st-helens-liverpool` | Navigation Road | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| St Helens (Liverpool) | motorcycle | `st-helens-liverpool-motorcycle` | Navigation Road | 14 | 1 | 0 | yes | Forward reconnection after a missed turn (1) |
| Stafford | car | `stafford` | Greyfriars Way | 5 | 7 | 3 | yes | Closures and roadworks (7); Similarity to other routes and self-repetition (2) |
| Stevenage | car | `stevenage` | Drapers Way | 12 | 1 | 2 | yes | Turn, access and direction restrictions (1); Forward reconnection after a missed turn (1) |
| Sunderland | car | `sunderland` | Riverbank Road | 7 | 7 | 1 | yes | Closures and roadworks (6); Forward reconnection after a missed turn (4) |
| Swindon | car | `swindon` | Fenn Close | 12 | 0 | 3 | yes | Similarity to other routes and self-repetition (2); Valid for the iOS navigation engine (1) |
| Swindon | motorcycle | `swindon-motorcycle` | Fenn Close | 12 | 0 | 3 | yes | Similarity to other routes and self-repetition (2); Valid for the iOS navigation engine (1) |
| Tilbury | car | `tilbury` | Russell Road | 5 | 0 | 10 | yes | Turn, access and direction restrictions (7); Estimated duration and distance (5) |
| Tolworth (London) | car | `tolworth-london` | Douglas Road | 0 | 14 | 1 | yes | Closures and roadworks (14); Forward reconnection after a missed turn (2) |
| Tolworth (London) | motorcycle | `tolworth-london-motorcycle` | Douglas Road | 2 | 13 | 0 | yes | Closures and roadworks (12); Forward reconnection after a missed turn (2) |
| Tottenham | car | `tottenham` | Selby Road | 13 | 0 | 2 | yes | Similarity to other routes and self-repetition (1); Valid for the iOS navigation engine (1) |
| Upton | car | `upton` | Arrowe Park Road | 9 | 6 | 0 | yes | Closures and roadworks (5); Forward reconnection after a missed turn (1) |
| Uxbridge (London) | car | `uxbridge-london` | Cowley Mill Road | 5 | 8 | 2 | yes | Closures and roadworks (5); Forward reconnection after a missed turn (5) |
| Uxbridge (London) | motorcycle | `uxbridge-london-motorcycle` | Cowley Mill Road | 2 | 11 | 2 | yes | Closures and roadworks (8); Forward reconnection after a missed turn (5) |
| Wallasey | car | `wallasey` | King Street | 5 | 1 | 9 | yes | Similarity to other routes and self-repetition (6); Turn, access and direction restrictions (5) |
| Wanstead (London) | car | `wanstead-london` | Hermon Hill | 5 | 7 | 3 | yes | Closures and roadworks (7); Valid for the iOS navigation engine (1) |
| Warrington | car | `warrington` | Festival Avenue | 6 | 5 | 4 | yes | Closures and roadworks (5); Valid for the iOS navigation engine (2) |
| Watford | car | `watford` | Otterspool Way | 10 | 1 | 4 | yes | Turn, access and direction restrictions (3); Similarity to other routes and self-repetition (2) |
| Watnall | lorry | `watnall-lorry` | Fernwood Drive | 8 | 4 | 3 | yes | Closures and roadworks (4); Lorry height, width, weight and access limits (3) |
| Wellingborough | car | `wellingborough` | Goldsmith Road | 12 | 0 | 3 | yes | Similarity to other routes and self-repetition (2); Turn, access and direction restrictions (1) |
| West Didsbury (Manchester) | car | `west-didsbury-manchester` | Christie Way | 8 | 3 | 4 | yes | Forward reconnection after a missed turn (4); Similarity to other routes and self-repetition (3) |
| West Wickham (London) | car | `west-wickham-london` | Glebe Way | 7 | 6 | 2 | yes | Closures and roadworks (5); Forward reconnection after a missed turn (1) |
| Widnes | car | `widnes` | Everite Road | 7 | 3 | 5 | yes | Estimated duration and distance (4); Similarity to other routes and self-repetition (2) |
| Wolverhampton | car | `wolverhampton` | Spring Road | 10 | 3 | 2 | yes | Valid for the iOS navigation engine (2); Closures and roadworks (2) |
| Wolverhampton | motorcycle | `wolverhampton-motorcycle` | Spring Road | 10 | 3 | 2 | yes | Closures and roadworks (2); Valid for the iOS navigation engine (2) |
| Wood Green (London) | car | `wood-green-london` | Lordship Lane | 10 | 1 | 4 | yes | Turn, access and direction restrictions (3); Valid for the iOS navigation engine (2) |
| Workington | car | `workington` | William Street | 8 | 1 | 6 | yes | Turn, access and direction restrictions (4); Similarity to other routes and self-repetition (4) |
| Workington | motorcycle | `workington-motorcycle` | William Street | 8 | 1 | 6 | yes | Similarity to other routes and self-repetition (4); Turn, access and direction restrictions (4) |
| Worksop | car | `worksop` | Coach Road | 11 | 1 | 3 | yes | Similarity to other routes and self-repetition (3); Closures and roadworks (1) |
| Worthing | car | `worthing` | Field Place | 12 | 1 | 2 | yes | Similarity to other routes and self-repetition (1); Valid for the iOS navigation engine (1) |
| Yeading (London) | car | `yeading-london` | Cygnet Way | 3 | 7 | 5 | yes | Similarity to other routes and self-repetition (4); Closures and roadworks (4) |
| Yeading (London) | lorry | `yeading-london-lorry` | Cygnet Way | 2 | 7 | 6 | yes | Closures and roadworks (7); Lorry height, width, weight and access limits (5) |
