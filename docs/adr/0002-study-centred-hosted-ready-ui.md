# A Study-centred interface built as if it were already hosted

The interface is organised around **Studies** and their **Study steps**
(Sources, Coding, Adjudication, Twin World, Report) instead of five
equal-rank tool views, because the primary **Researcher** has never used a
terminal and needs to see the next step. It is also built for a future
hosted service: material arrives by upload or by fetching public sources,
never by typing a local folder path, and each Study has its own id and
storage. The server still binds to localhost and has no login for now; a
double-click launcher starts it, and a terminal start stays documented for
those who want it.

## Considered Options

- Keep the five tool views (Studio, Observatory, Network, Adjudication,
  Lab): rejected; it asks the Researcher to understand the whole method
  before starting.
- Keep local folder paths for input: rejected; unusable for the primary user
  and impossible once hosted.
