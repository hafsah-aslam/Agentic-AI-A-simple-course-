# WISH coursework: what it asks for and how this solution does it

## The idea in one paragraph
A space holiday complex has **worlds** that are joined by **one-way shuttles**. Each customer has a **card**. A card can take a shuttle only if all four rules pass:
1. the card is on the shuttle's **source** world
2. the card's luxury rating is at least the destination's rating
3. the destination is **not full**
4. the card has **enough bitcoins**

A normal journey costs 4 bitcoins and earns 1 point. You can swap 3 points for 1 bitcoin.

## Task by task

| Task | What it asks | Where it's done |
|---|---|---|
| 1 Card (13) | Fields, constructor, accessors, add/deduct coins, update after a shuttle trip, "enough coins?", convert points, toString. CardTester shows expected vs actual | `Card.java`, `CardTester.java` |
| 2 World + Shuttle (17) | World keeps an ArrayList of cards and has `arrive`, `depart`, `isFull`, `hasCard`, card details and toString. Shuttle has a `canFly(card)` check and a `fly(card)` move. **No println** | `World.java`, `Shuttle.java` |
| 3 Complex (25) | Fill in the skeleton: 3 ArrayLists, Home at index 0, load the worlds, shuttles and cards. `canFly`/`fly` carry most of the marks | `Complex.java` |
| 4 ComplexUI (5) | Fill in the empty menu methods using **only WISH methods** | `ComplexUI.java` |
| 5 MyTester (20) | `WISH wayward = new Complex(...)` (polymorphism), with `doTest()` running a planned, commented test story | `MyTester.java` |
| 6 Docs (5) | A tidy BlueJ class diagram and Javadoc comments | `package.bluej` layout, comments everywhere |
| 7 Inheritance (10) | Tourist, Corporate and Guide cards extend Card and override `toString()` | `TouristCard`, `CorporateCard`, `GuideCard` |
| 8 Demo (25) | Live changes in class. **This caps your whole mark**, so learn the code | n/a |

## Wayward Worlds data (from Appendix A)
| No. | World | Rating | Capacity | Activity |
|---|---|---|---|---|
| 100 | Home | 0 | 1000 | Social |
| 101 | Sprite | 1 | 100 | Fine Dining |
| 102 | Tropicana | 3 | 10 | Sports |
| 103 | Fanta | 5 | 2 | CGI Games |
| 104 | Soda | 1 | 1 | Spa |

Shuttles: ABC1 Home to Sprite, BCD2 Sprite to Home, CDE3 Sprite to Tropicana, DEF4 Tropicana to Sprite, EFG5 Fanta to Sprite, GHJ6 Sprite to Soda, HJK7 Soda to Sprite, JKL8 Tropicana to Fanta.

## Key design points (be ready to explain these in the demo)
- **The rules live in one place.** `Shuttle.getRefusalReason(card)` checks all four rules. It returns `""` if the card is OK, or the reason if not. Both `canFly()` and `fly()` use it, so there's no repeated code.
- **Complex only finds objects and passes them on.** If the card or shuttle doesn't exist, it says so. If both exist, the Shuttle does the work.
- **Inheritance through overriding.** Card has `getJourneyCost()` (4) and `getJourneyPoints()` (1). Subclasses override these:
  - Tourist: cost 3
  - Corporate: cost 3, and `takeShuttle()` also uses one free drink
  - Guide: cost 0, points 0, and `takeShuttle()` also adds 1 to the guide score
- **Only ComplexUI and the testers print anything.** All other classes return Strings.

## Demo tips: common changes and where to make them
- *New world or shuttle* → add one line in `loadWorlds()` or `setUpShuttles()` in Complex.
- *New card* → add one line in `loadCards()`.
- *Change the journey cost* → change `JOURNEY_COST` in Card, or override `getJourneyCost()` in a subclass.
- *New card type* → copy `TouristCard`, change the extra field and the overrides.
- *New rule for flying* → add one more `if` inside `Shuttle.getRefusalReason()`.
- *Demo class* → copy the style of `MyTester` and use `WISH x = new Complex("...")`.

## Before you submit
1. Put your details in `Teamwork.java`: surname, first name and SRN (and your partner's if you have one).
2. Replace `@author (your name)` at the top of each class you wrote.
3. Open the project in BlueJ, click **Compile**, then run `MyTester.main()`. It should show "70 tests passed, 0 tests failed".
4. Zip the whole `cwk1 - students` folder, submit it, and keep an unzipped copy on OneDrive.
