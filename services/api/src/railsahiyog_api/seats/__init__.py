"""Seat checks (DECISIONS.md R1-Q8, R2-Q3, R2-Q7, R3-Q3, R4-Q2; RESEARCH.md 9.6).

Routes are found first; seat availability is then checked per leg through a
swappable provider (indianrailapi.com, RailRadar, or a mock), behind a cache,
a daily budget and a concurrency limit, and streamed to the client with
Server-Sent Events.
"""
