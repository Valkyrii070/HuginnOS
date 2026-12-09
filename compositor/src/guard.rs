//! A compositor panic: logged in full, and survived where Rust can (backlog 34).
//!
//! Any panic, on any thread, is logged with where it happened and a backtrace to stderr, which the session keeps in
//! ~/.local/share/huginn/session.log and problem reports read. A panic in the event loop's own Rust work (drawing,
//! input, timers, screens coming and going, D-Bus calls) skips what it was doing and the screens are drawn again;
//! three in a minute means something is broken for good, and the session ends as it would have.
//!
//! What this can't catch: a panic while a client's request is handled. Requests come through libwayland (Smithay's
//! `use_system_lib`, wanted by EGL), whose C code calls Rust through `extern "C"` functions, and a panic can't unwind
//! through those: Rust aborts at once (the log above is still written first). Those causes are fixed one by one.
//! What a catch can't put right: whatever the panicking code had half changed stays so (a window half placed; a
//! poisoned lock makes the next use panic too, and the strike count then ends it); a lost graphics card; a panic
//! while unwinding (an abort). The build must keep the default `panic = "unwind"` (Cargo.toml sets no `panic`): with
//! "abort" nothing could be caught.

use std::any::Any;
use std::collections::VecDeque;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::time::{Duration, Instant};

/// What a panic said, as text.
pub fn said(payload: &(dyn Any + Send)) -> &str {
    if let Some(s) = payload.downcast_ref::<&str>() {
        s
    } else if let Some(s) = payload.downcast_ref::<String>() {
        s
    } else {
        "(no message)"
    }
}

/// Every panic, on any thread, caught or not: in full to stderr. (Not through `tracing`: that may be what panicked.)
/// The backtrace first and the one-line summary last, so the end of the log says what happened.
pub fn install_hook() {
    std::panic::set_hook(Box::new(|info| {
        let thread = std::thread::current();
        let at = info.location().map(|l| format!("{}:{}", l.file(), l.line())).unwrap_or_else(|| "?".into());
        let trace = std::backtrace::Backtrace::force_capture();
        #[allow(clippy::disallowed_macros)]
        {
            eprintln!("huginn-compositor: backtrace of the panic below:\n{trace}");
            eprintln!(
                "huginn-compositor: PANIC in thread '{}' at {at}: {}",
                thread.name().unwrap_or("?"),
                said(info.payload())
            );
        }
    }));
}

/// Counts panics: more than `limit` within `window` and it's time to give up.
pub struct Strikes {
    limit: usize,
    window: Duration,
    times: VecDeque<Instant>,
}

impl Strikes {
    pub fn new(limit: usize, window: Duration) -> Self {
        Strikes { limit, window, times: VecDeque::new() }
    }

    /// One more panic at `now`: true to carry on, false when there have been too many lately.
    pub fn carry_on(&mut self, now: Instant) -> bool {
        while self.times.front().is_some_and(|t| now.duration_since(*t) > self.window) {
            self.times.pop_front();
        }
        self.times.push_back(now);
        self.times.len() <= self.limit
    }
}

/// Runs one round of the event loop. A panic in it is skipped (the hook has logged it) and comes back as its
/// message, unless there have been too many lately: then it goes on up and the session ends.
pub fn catch<R>(strikes: &mut Strikes, f: impl FnOnce() -> R) -> Result<R, String> {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(r) => Ok(r),
        Err(p) if !strikes.carry_on(Instant::now()) => {
            tracing::error!("Too many panics lately: ending the session");
            std::panic::resume_unwind(p)
        }
        Err(p) => Err(said(&*p).to_owned()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strikes_count_only_recent_panics() {
        let mut s = Strikes::new(2, Duration::from_secs(60));
        let t = Instant::now();
        assert!(s.carry_on(t));
        assert!(s.carry_on(t + Duration::from_secs(1)));
        assert!(!s.carry_on(t + Duration::from_secs(2)), "a third within the minute is too many");
        let mut s = Strikes::new(2, Duration::from_secs(60));
        assert!(s.carry_on(t));
        assert!(s.carry_on(t + Duration::from_secs(30)));
        assert!(s.carry_on(t + Duration::from_secs(91)), "the first two are over a minute old by then");
    }

    #[test]
    fn a_panic_is_skipped_until_there_are_too_many() {
        let mut s = Strikes::new(2, Duration::from_secs(60));
        assert_eq!(catch(&mut s, || panic!("plain")).unwrap_err(), "plain");
        assert_eq!(catch(&mut s, || panic!("with {}", 2)).unwrap_err(), "with 2");
        assert_eq!(catch(&mut s, || 5).unwrap(), 5);
        let third = catch_unwind(AssertUnwindSafe(|| catch(&mut s, || panic!("third"))));
        assert_eq!(said(&*third.unwrap_err()), "third", "the third in a minute goes on up, as it was");
    }
}
