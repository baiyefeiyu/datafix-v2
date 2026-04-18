# 系统快照/备份状态

## ✅ 当前备份文件

### 项目备份
| 文件名 | 大小 | 时间 |
|--------|------|------|
| material_similarity_backup_20260324_012349.tar.gz | 4.2GB | 01:23:49 |
| material_similarity_backup_20260324_013737.tar.gz | 1.1GB | 01:37:37 |
| package_list_20260324_012545.txt | 30KB | 01:25:45 |

**位置**: `/tmp/wsl_backup/`

---

## 📦 备份内容

### 包含
- ✅ 完整源代码（main_enhanced.py, gpu_similarity.py 等）
- ✅ Python 虚拟环境（venv）
- ✅ 知识图谱数据
- ✅ 配置文件
- ✅ 文档

### 排除（新备份）
- ❌ *.log 日志文件
- ❌ __pycache__ 缓存

---

## 🔧 完整 WSL 快照（需要在 Windows 执行）

在 **Windows PowerShell（管理员）** 执行：

```powershell
# 1. 关闭 WSL
wsl --shutdown

# 2. 导出整个 Ubuntu 发行版
wsl --export Ubuntu-24.04 D:\WSL_Backup\ubuntu_snapshot_$(Get-Date -Format 'yyyyMMdd_HHmmss').tar

# 3. 验证
wsl --list --verbose

# 4. 恢复（如需要）
wsl --import Ubuntu-Restore D:\WSL_Restore D:\WSL_Backup\ubuntu_snapshot_*.tar
```

---

## ♻️ 恢复备份

### 从 tar.gz 恢复项目
```bash
cd /home/baiyefeiyu/claude-workspace
rm -rf complete_material_similarity_dev
mkdir -p complete_material_similarity_dev
tar -xzf /tmp/wsl_backup/material_similarity_backup_*.tar.gz -C complete_material_similarity_dev
cd complete_material_similarity_dev
source venv/bin/activate
```

### 从 WSL 快照恢复
```powershell
# Windows 执行
wsl --import Ubuntu-Restore D:\WSL_Restore D:\WSL_Backup\ubuntu_snapshot.tar
wsl -d Ubuntu-Restore
```

---

## 📊 当前系统状态

| 项目 | 状态 |
|------|------|
| 应用运行 | ✅ 运行中 (PID 21089) |
| GPU | ✅ RTX 3060 正常 |
| 模型 | ✅ BERT 已加载 |
| 知识图谱 | ✅ 0 个实体（空） |
| 备份 | ✅ 2 份项目备份 |

---

**更新时间**: 2026-03-24 01:39
**访问地址**: http://192.168.2.5:16601
