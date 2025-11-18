# Sample HAR Files

This directory contains HAR (HTTP Archive) files for testing the Backend Replication Agent.

## 📁 Included Files

- `test_app.har` - Example HAR file with Projects and Tasks APIs
- Your HAR files go here

## 🎯 How to Capture HAR Files

### Quick Steps:

1. **Open Chrome** → Go to your target application
2. **Press F12** → Open DevTools
3. **Go to Network tab**
4. **Check "Preserve log"**
5. **Use the application** (navigate, create, edit, delete)
6. **Right-click in Network** → "Save all as HAR with content"
7. **Save here** → `samples/your-app.har`

### Tips for Good HAR Capture:

- ✅ Clear browser cache first
- ✅ Perform complete workflows (CRUD operations)
- ✅ Navigate through all pages you want
- ✅ Capture various scenarios (empty, full, errors)
- ⚠️ Remove sensitive data (tokens, passwords) before using

## 🚀 Using Your HAR File

```bash
# After saving HAR file here:
cd ..
./run_agent.sh --har samples/your-app.har --output your_backend
```

## 🔒 Security Note

HAR files may contain:
- Authentication tokens
- API keys  
- Session cookies
- Personal information

**Always remove sensitive data before committing or sharing!**

## 📖 More Information

See main [README.md](../README.md) for complete documentation.
