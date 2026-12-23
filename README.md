# ChessMate

Browse, study and review your Chess.com games on your own Windows computer, and practise your openings.

![Game review with an evaluation bar and move ratings](docs/analysis.png)

## What it does

- **Games:** find any player's games by month, read the notation, and copy or save the PGN.
- **Analysis:** review a game with Stockfish, with an evaluation, accuracy and a rating for each move.
- **Openings practice:** learn 100 openings, then play them from memory. The ones you get wrong come back more often.
- **Statistics:** see your rating graph, results by opening and opponent, streaks and how your games end.
- **Study tools:** keep notes, favourites and saved positions, and see which areas to work on.
- **Themes:** Dark, Light, Midnight, OLED and Forest.

| Openings practice | Statistics |
| --- | --- |
| ![Practising the Evans Gambit](docs/openings-practice.png) | ![Statistics for one month](docs/statistics.png) |

The screenshots use made-up games.

## Install

You need Windows and [Python 3.12 or newer](https://www.python.org/downloads/). There are no Python packages to install.

**Easiest:** download the ChessMate zip from this repository's Releases page. It includes Stockfish. Unzip the whole folder and double-click `chess_notation_app.pyw`.

**From the source code:**

1. Choose **Code**, then **Download ZIP**, and unzip it. You can also clone the repository.
2. Download [Stockfish for Windows](https://stockfishchess.org/download/) and unzip it into the ChessMate folder. Only Analysis needs it, and it is too large to keep in this repository.
3. Double-click `chess_notation_app.pyw`.

Then type a Chess.com username and press **Find games**. Keep `openings.json` and the `icons` folder next to the app.

## Your data

- Notes, favourites, saved positions, openings progress and your theme are saved in your user folder, in `chess_notation_data.json`.
- **Load full history** keeps a copy of the games there too, in a file starting with `chess_history_`.
- Analysis writes `stockfish_analysis.log` next to the app. It is safe to delete, but it contains folder paths from your computer, so check it before sharing it.
- The app only contacts Chess.com, to fetch the games of the username you enter.

## Licence and credits

ChessMate is free software under the [GNU Affero General Public License v3.0](LICENSE).

- The opening book and the rules for Great and Brilliant moves follow [Chesskit](https://github.com/GuillaumeSD/Chesskit), licensed under AGPL-3.0.
- [Stockfish](https://stockfishchess.org) is a separate program, licensed under GPL-3.0.

ChessMate is not affiliated with Chess.com.
