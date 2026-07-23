# Rollover Hotkey

- `increase_shortcut`: key that adds 1 hour to the day reset time. Default `<`.
- `decrease_shortcut`: key that subtracts 1 hour. Default `>` (Shift+`<`).
- `default_shortcut`: key that sets the reset time to `default_rollover`. Default
  `Ctrl+<`.
- `default_rollover`: the "home" reset hour (0-23). Auto-filled with your current
  value on first run. Change it here to set your own default.
- `reset_on_review_end`: when `true`, the reset time returns to `default_rollover`
  when you finish your reviews (the queue is empty). Leaving the reviewer with cards
  still due does not trigger it.
- `auto_extend_on_reviews`: when `true`, entering the reviewer arms a one-shot
  timer that fires exactly when only `threshold` minutes are left before the day
  ends; at that moment the reset time is bumped +1 hour so intraday cards don't
  roll over to tomorrow, and the timer re-arms for the next boundary (~1h later).
  Leaving or finishing reviews cancels the timer.
- `extend_threshold_minutes`: threshold in minutes. On first install it is seeded
  automatically with the largest time that can appear on an answer button across
  your deck presets (including Anki's longer Hard delay on the final learning step,
  last step x1.5); it falls back to 15 if nothing can be detected. The "Detect from
  decks" button in the settings dialog recomputes it at any time.
