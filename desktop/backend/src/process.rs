// Match both the creation timestamp reported by psutil and the executable name.
// Looking up a PID alone is insufficient after Windows reuses a process ID.
#[cfg(windows)]
pub fn alive(pid: u32, created: f64) -> bool {
    use std::ffi::c_void;
    type Handle = *mut c_void;
    #[repr(C)]
    #[derive(Default)]
    struct FileTime {
        low: u32,
        high: u32,
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn OpenProcess(access: u32, inherit: i32, pid: u32) -> Handle;
        fn GetProcessTimes(
            h: Handle,
            start: *mut FileTime,
            end: *mut FileTime,
            kernel: *mut FileTime,
            user: *mut FileTime,
        ) -> i32;
        fn WaitForSingleObject(h: Handle, timeout: u32) -> u32;
        fn QueryFullProcessImageNameW(h: Handle, flags: u32, path: *mut u16, len: *mut u32) -> i32;
        fn CloseHandle(h: Handle) -> i32;
    }
    let mut time = FileTime::default();
    let mut path = [0u16; 32768];
    let mut len = path.len() as u32;
    // SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION. All out pointers refer
    // to separate initialized buffers and the handle is closed on every path.
    unsafe {
        let h = OpenProcess(0x00101000, 0, pid);
        if h.is_null() {
            return false;
        }
        let ok = WaitForSingleObject(h, 0) == 258
            && GetProcessTimes(
                h,
                &mut time,
                &mut FileTime::default(),
                &mut FileTime::default(),
                &mut FileTime::default(),
            ) != 0
            && QueryFullProcessImageNameW(h, 0, path.as_mut_ptr(), &mut len) != 0;
        CloseHandle(h);
        if !ok {
            return false;
        }
    }
    let stamp = ((time.high as u64) << 32) | time.low as u64;
    matches_client(
        stamp,
        created,
        &String::from_utf16_lossy(&path[..len as usize]),
    )
}

#[cfg(any(windows, test))]
fn matches_client(stamp: u64, created: f64, path: &str) -> bool {
    let unix = stamp as f64 / 10_000_000. - 11_644_473_600.;
    (created - unix).abs() < 0.01
        && path
            .rsplit('\\')
            .next()
            .is_some_and(|s| s.eq_ignore_ascii_case("WizardGraphicalClient.exe"))
}

#[cfg(not(windows))]
pub fn alive(_: u32, _: f64) -> bool {
    false
}

#[test]
fn rejects_pid_reuse() {
    let stamp = 133444736000000000;
    let exe = r"C:\Game\WizardGraphicalClient.exe";
    assert!(matches_client(stamp, 1700000000., exe));
    assert!(!matches_client(stamp, 1700000001., exe));
    assert!(!matches_client(stamp, 1700000000., "other.exe"));
}
