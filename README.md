# The Last 365

A realistic, story-driven, third-person open-world game for Windows PC, built in Unreal Engine 5.8.4.

Will Tolliver has one year before his whole town turns. He works, builds and pretends everything is fine, while hiding from the girl he adopted that he caused her father's death.

**Status:** story written, project set up. There is no playable build yet.

## Documents
- [The full storyline](docs/STORYLINE.md) (contains every spoiler)
- [Architecture and current state](ARCHITECTURE.md)
- [Shared decisions and clashes](NOTES.md)
- What each AI agent changed: [Claude](logs/CLAUDE_LOG.md), [ChatGPT](logs/GPT_LOG.md)
- Rules both agents must follow: [CLAUDE.md](CLAUDE.md) and [AGENTS.md](AGENTS.md), identical

## Setup
1. Install **Unreal Engine 5.8.4** from the Epic Games Launcher. Everyone must use the same version: files saved in a newer engine do not open in an older one.
2. Install [Git LFS](https://git-lfs.com), then run `git lfs install` once.
3. Clone the repository and open `TheLast365.uproject`.

## Working together
- Pull before you start and push when you finish.
- Unreal maps and assets cannot be merged. Agree on who is editing a map before opening it.
- Put larger work on its own branch.
