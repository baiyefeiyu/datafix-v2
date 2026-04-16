# WSL 系统快照/备份指南

## ✅ 已自动创建的备份

### 1. 项目数据备份
- **位置**: `/tmp/wsl_backup/material_similarity_backup_YYYYMMDD_HHMMSS.tar.gz`
- **大小**: 约 921MB
- **内容**: complete_material_similarity_dev 目录所有文件（包括 venv、数据、代码）

### 2. 已安装包列表
- **位置**: `/tmp/wsl_backup/package_list_YYYYMMDD_HHMMSS.txt`
- **内容**: 所有通过 apt 安装的包

---

## 🔧 完整 WSL 快照（需要在 Windows 执行）

### 方法 1: 使用 wsl --export 导出整个系统

在 **Windows PowerShell（管理员）** 执行：

```powershell
# 1. 查看 WSL 发行版名称
wsl --list --verbose

# 2. 导出整个发行版为 tar 文件
wsl --export Ubuntu-24.04 D:\WSL_Backup\ubuntu_backup_20260324.tar

# 3. 查看导出文件
dir D:\WSL_Backup\

# 4. 恢复/导入快照
wsl --import Ubuntu-Restore D:\WSL_Restore D:\WSL_Backup\ubuntu_backup_20260324.tar

# 5. 删除发行版（谨慎使用）
wsl --unregister Ubuntu-24.04
```

### 方法 2: 使用 Windows 系统还原点

```powershell
# 创建系统还原点
Checkpoint-Computer -Description "WSL Backup $(Get-Date -Format 'yyyyMMdd_HHmmss')"

# 查看所有还原点
Get-ComputerRestorePoint | Sort-Object CreationTime -Descending | Select-Object -First 10

# 恢复到指定还原点
Restore-Computer -RestorePoint "还原点 ID"
```

---

## 🚀 快速备份脚本

在 Windows 创建 `backup_wsl.ps1`：

```powershell
$backupDir = "D:\WSL_Backup"
$date = Get-Date -Format "yyyyMMdd_HHmmss"
$wslName = "Ubuntu-24.04"

New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
wsl --export $wslName "$backupDir\${wslName}_backup_${date}.tar"

Write-Host "备份完成：$backupDir\${wslName}_backup_${date}.tar"
```

---

## 📋 从备份恢复

### 恢复项目文件

```bash
# 从 tar.gz 备份恢复
cd /home/baiyefeiyu/claude-workspace
rm -rf complete_material_similarity_dev
mkdir -p complete_material_similarity_dev
tar -xzf /tmp/wsl_backup/material_similarity_backup_*.tar.gz -C complete_material_similarity_dev

# 重新激活虚拟环境
cd complete_material_similarity_dev
source venv/bin/activate

# 验证
python -c "import torch; print('OK')"
```

### 恢复 apt 包

```bash
# 保存当前包列表
dpkg --get-selections > /tmp/package_list.txt

# 恢复包列表
sudo xargs -a /tmp/wsl_backup/package_list_*.txt apt install -y
```

---

## 📊 备份文件大小参考

| 类型 | 大小 | 说明 |
|------|------|------|
| 项目备份 | ~1GB | 包含 venv、依赖、数据 |
| 完整 WSL | ~5-10GB | 整个发行版 |
| 包列表 | ~30KB | 纯文本 |

---

## ⚠️ 注意事项

1. **WSL 导出需要 Windows 权限** - 必须以管理员身份运行 PowerShell
2. **导出时 WSL 应停止运行** - 先执行 `wsl --shutdown`
3. **备份到外部存储** - 避免系统重装时丢失
4. **定期更新备份** - 特别是安装新依赖后

---

**备份创建时间**: 2026-03-24
**备份位置**: `/tmp/wsl_backup/`
