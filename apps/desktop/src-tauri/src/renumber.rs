//! Đổi nhanh số thứ tự đầu tên tệp ("001_ảnh.jpg" → "004_ảnh.jpg") trong một thư mục.
//!
//! Khi trang nguồn ra thêm ảnh, các lượt tải sau đánh số lại từ 001 và lẫn với lượt cũ.
//! Công cụ này cộng (hoặc trừ) một độ lệch vào số thứ tự của MỌI tệp có tiền tố dạng
//! `<số>_` trong thư mục, giữ nguyên phần tên còn lại. Phần lập kế hoạch là hàm thuần
//! (`plan`) để kiểm thử mà không cần đụng tới ổ đĩa.

use serde::Serialize;
use std::collections::{HashMap, HashSet};
use std::path::Path;

/// Số chữ số tối đa của tiền tố (cùng giới hạn với `order_prefix` của yt-dlp).
const MAX_DIGITS: usize = 8;
/// Đệm số 0 tối thiểu — khớp `orderPrefix` phía giao diện ("001_").
const MIN_WIDTH: usize = 3;
const MAX_NUMBER: u64 = 99_999_999;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Rename {
    pub from: String,
    pub to: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct RenumberReport {
    pub folder: String,
    /// Số tệp có số thứ tự trong thư mục (kể cả tệp không đổi tên).
    pub numbered: usize,
    /// Số tệp thực sự được đổi tên (hoặc sẽ đổi, khi chỉ xem trước).
    pub renamed: usize,
    /// Vài cặp đầu tiên để người dùng kiểm tra trước khi bấm áp dụng.
    pub samples: Vec<Rename>,
    pub dry_run: bool,
}

/// "007_abc.jpg" → (7, "abc.jpg"). Cần 1–8 chữ số, dấu "_" và phần tên không rỗng.
fn parse_prefix(name: &str) -> Option<(u64, &str)> {
    let digits = name.bytes().take_while(u8::is_ascii_digit).count();
    if digits == 0 || digits > MAX_DIGITS {
        return None;
    }
    let rest = name[digits..].strip_prefix('_')?;
    if rest.is_empty() {
        return None;
    }
    Some((name[..digits].parse().ok()?, rest))
}

fn format_name(number: u64, width: usize, rest: &str) -> String {
    format!("{number:0width$}_{rest}")
}

/// Lập kế hoạch đổi tên: `names` là MỌI tên trong thư mục, `sources` là phần tên được phép
/// đổi (tệp thường). Kết quả đã xếp theo thứ tự thực hiện an toàn — cộng thì đổi số lớn
/// trước, trừ thì đổi số nhỏ trước — nên không bao giờ ghi đè lên một tệp chưa kịp đổi.
pub fn plan(names: &[String], sources: &[String], delta: i64) -> Result<Vec<Rename>, String> {
    let numbered: Vec<(u64, &str, &str)> = sources
        .iter()
        .filter_map(|name| parse_prefix(name).map(|(n, rest)| (n, rest, name.as_str())))
        .collect();
    if numbered.is_empty() {
        return Err(
            "Thư mục này không có tệp nào đánh số ở đầu tên (dạng 001_tên.jpg) để đổi.".to_string(),
        );
    }

    let mut renumbered = Vec::with_capacity(numbered.len());
    for &(n, rest, name) in &numbered {
        let moved = i128::from(n) + i128::from(delta);
        if moved < 1 {
            return Err(format!(
                "Không giảm được {delta}: tệp “{name}” sẽ có số {moved} (số thứ tự nhỏ nhất là 1)."
            ));
        }
        if moved > i128::from(MAX_NUMBER) {
            return Err(format!("Số thứ tự của tệp “{name}” vượt quá {MAX_NUMBER}."));
        }
        renumbered.push((n, moved as u64, rest, name));
    }

    // Mọi tệp cùng độ rộng mới, để thư mục sắp theo tên vẫn đúng thứ tự khi số dài ra
    // (999 → 1000) hoặc khi tệp cũ đệm số 0 không đều.
    let max_new = renumbered.iter().map(|(_, moved, ..)| *moved).max().unwrap_or(1);
    let width = MIN_WIDTH.max(max_new.to_string().len());

    let source_set: HashSet<&str> = numbered.iter().map(|(_, _, name)| *name).collect();
    let occupied: HashSet<&str> = names.iter().map(String::as_str).collect();
    let mut targets: HashMap<String, &str> = HashMap::new();
    let mut changes: Vec<(u64, Rename)> = Vec::new();
    for &(old_n, new_n, rest, name) in &renumbered {
        let to = format_name(new_n, width, rest);
        if let Some(other) = targets.insert(to.clone(), name) {
            return Err(format!("Hai tệp “{other}” và “{name}” sẽ trùng tên “{to}”."));
        }
        if to == name {
            continue;
        }
        // Đích đang có một mục khác (tệp không đánh số, thư mục…) không nằm trong lượt đổi
        if occupied.contains(to.as_str()) && !source_set.contains(to.as_str()) {
            return Err(format!("Đã có “{to}” trong thư mục — không đổi “{name}” để khỏi ghi đè."));
        }
        changes.push((old_n, Rename { from: name.to_string(), to }));
    }

    if delta >= 0 {
        changes.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| b.1.from.cmp(&a.1.from)));
    } else {
        changes.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.from.cmp(&b.1.from)));
    }
    Ok(changes.into_iter().map(|(_, r)| r).collect())
}

/// Đổi số thứ tự các tệp trong `dir` (không đệ quy). `dry_run`: chỉ lập kế hoạch.
pub fn renumber_dir(dir: &Path, delta: i64, dry_run: bool) -> Result<RenumberReport, String> {
    let mut names = Vec::new();
    let mut sources = Vec::new();
    let entries = std::fs::read_dir(dir).map_err(|e| format!("Không đọc được thư mục: {e}"))?;
    for entry in entries.flatten() {
        let Ok(name) = entry.file_name().into_string() else { continue };
        if entry.file_type().map(|t| t.is_file()).unwrap_or(false) {
            sources.push(name.clone());
        }
        names.push(name);
    }
    let numbered = sources.iter().filter(|n| parse_prefix(n).is_some()).count();
    let changes = plan(&names, &sources, delta)?;

    let report = RenumberReport {
        folder: dir.to_string_lossy().to_string(),
        numbered,
        renamed: changes.len(),
        samples: changes.iter().rev().take(5).rev().cloned().collect(),
        dry_run,
    };
    if dry_run {
        return Ok(report);
    }

    let mut done: Vec<&Rename> = Vec::new();
    for change in &changes {
        if let Err(e) = std::fs::rename(dir.join(&change.from), dir.join(&change.to)) {
            // Trả các tệp đã đổi về như cũ để thư mục không bị đánh số dở dang
            for undone in done.iter().rev() {
                let _ = std::fs::rename(dir.join(&undone.to), dir.join(&undone.from));
            }
            return Err(format!("Không đổi được tên “{}”: {e} (đã hoàn tác)", change.from));
        }
        done.push(change);
    }
    Ok(report)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn v(items: &[&str]) -> Vec<String> {
        items.iter().map(|s| s.to_string()).collect()
    }

    fn pairs(changes: &[Rename]) -> Vec<(String, String)> {
        changes.iter().map(|c| (c.from.clone(), c.to.clone())).collect()
    }

    #[test]
    fn parses_only_well_formed_prefixes() {
        assert_eq!(parse_prefix("007_abc.jpg"), Some((7, "abc.jpg")));
        assert_eq!(parse_prefix("1_x"), Some((1, "x")));
        assert_eq!(parse_prefix("abc.jpg"), None);
        assert_eq!(parse_prefix("123.jpg"), None);
        assert_eq!(parse_prefix("007_"), None);
        assert_eq!(parse_prefix("_x"), None);
        assert_eq!(parse_prefix("123456789_x"), None);
    }

    #[test]
    fn shifting_up_renames_highest_numbers_first() {
        let names = v(&["001_a.jpg", "002_b.jpg", "003_c.jpg"]);
        let plan = plan(&names, &names, 3).unwrap();
        assert_eq!(
            pairs(&plan),
            vec![
                ("003_c.jpg".into(), "006_c.jpg".into()),
                ("002_b.jpg".into(), "005_b.jpg".into()),
                ("001_a.jpg".into(), "004_a.jpg".into()),
            ]
        );
    }

    #[test]
    fn shifting_down_renames_lowest_numbers_first() {
        let names = v(&["004_a.jpg", "005_b.jpg"]);
        let plan = plan(&names, &names, -3).unwrap();
        assert_eq!(
            pairs(&plan),
            vec![("004_a.jpg".into(), "001_a.jpg".into()), ("005_b.jpg".into(), "002_b.jpg".into())]
        );
    }

    #[test]
    fn same_name_files_never_overwrite_each_other_while_shifting() {
        // 001_a → 002_a phải đợi 002_a dời đi trước
        let names = v(&["001_a", "002_a", "003_a"]);
        let order: Vec<String> = plan(&names, &names, 1).unwrap().into_iter().map(|r| r.from).collect();
        assert_eq!(order, vec!["003_a", "002_a", "001_a"]);
    }

    #[test]
    fn refuses_to_go_below_one() {
        let names = v(&["001_a.jpg", "002_b.jpg"]);
        assert!(plan(&names, &names, -1).unwrap_err().contains("001_a.jpg"));
    }

    #[test]
    fn widens_every_name_when_numbers_grow_longer() {
        let names = v(&["998_a", "999_b"]);
        let plan = plan(&names, &names, 2).unwrap();
        assert_eq!(pairs(&plan), vec![("999_b".into(), "1001_b".into()), ("998_a".into(), "1000_a".into())]);
    }

    #[test]
    fn ignores_files_without_a_number_and_refuses_to_overwrite_them() {
        let names = v(&["001_a.jpg", "ghi-chu.txt", "004_a.jpg"]);
        // 001_a.jpg → 004_a.jpg đè lên 004_a.jpg nhưng 004_a.jpg cũng đổi → hợp lệ
        let ok = plan(&names, &names, 3).unwrap();
        assert_eq!(ok.len(), 2);
        assert!(ok.iter().all(|r| r.from != "ghi-chu.txt"));

        // Thư mục trùng tên đích thì từ chối
        let names = v(&["001_a", "002_a"]);
        let sources = v(&["001_a"]);
        assert!(plan(&names, &sources, 1).unwrap_err().contains("002_a"));
    }

    #[test]
    fn duplicate_targets_are_rejected() {
        let names = v(&["1_a", "001_a"]);
        assert!(plan(&names, &names, 0).unwrap_err().contains("trùng"));
    }

    #[test]
    fn folder_without_numbered_files_is_an_error() {
        let names = v(&["a.jpg", "b.jpg"]);
        assert!(plan(&names, &names, 1).is_err());
    }

    #[test]
    fn renames_files_on_disk_and_supports_dry_run() {
        let dir = std::env::temp_dir().join(format!("renumber-test-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        for name in ["001_a.jpg", "002_b.jpg", "003_c.mp4", "note.txt"] {
            std::fs::write(dir.join(name), name).unwrap();
        }

        let preview = renumber_dir(&dir, 10, true).unwrap();
        assert!(preview.dry_run);
        assert_eq!(preview.renamed, 3);
        assert!(dir.join("001_a.jpg").exists(), "xem trước không được đổi tên thật");

        let done = renumber_dir(&dir, 10, false).unwrap();
        assert_eq!(done.renamed, 3);
        let mut now: Vec<String> = std::fs::read_dir(&dir)
            .unwrap()
            .map(|e| e.unwrap().file_name().into_string().unwrap())
            .collect();
        now.sort();
        assert_eq!(now, vec!["011_a.jpg", "012_b.jpg", "013_c.mp4", "note.txt"]);
        assert_eq!(std::fs::read_to_string(dir.join("011_a.jpg")).unwrap(), "001_a.jpg");

        // Lùi lại về như cũ
        renumber_dir(&dir, -10, false).unwrap();
        assert!(dir.join("001_a.jpg").exists() && dir.join("003_c.mp4").exists());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
