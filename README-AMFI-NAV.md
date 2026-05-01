# AMFI NAV Parser & Uploader

A specialized Python script for downloading daily NAV data from AMFI (Association of Mutual Funds in India) and uploading to a Supabase database. This project is completely independent of the Core Ledger project.

## 🚀 Features

- **Automated Data Download**: Fetches live NAV data from AMFI's official source
- **Smart Data Parsing**: Handles pipe-delimited format with proper cleaning and validation
- **Deduplication**: UPSERT logic prevents duplicate NAVs for same scheme on same day
- **Batch Processing**: Processes large datasets in batches to avoid timeouts
- **Error Handling**: Comprehensive logging and error recovery
- **Scheduled Automation**: GitHub Action for daily 9:00 PM IST execution
- **Public Access**: RLS policies allow public read access while maintaining security

## 📋 Prerequisites

### Environment Variables

Create a `.env` file in the `Resources/` directory with the following variables:

```bash
# Supabase NAV Project Credentials
SUPABASE_URL_NAV=your_supabase_url_nav
SUPABASE_KEY_NAV=your_supabase_key_nav
SUPABASE_SECRET_ROLE_KEY_NAV=your_supabase_secret_role_key_nav
```

### Database Setup

1. Run the SQL migration to create the `daily_navs` table:
   ```bash
   # Execute this SQL in your Supabase project
   cat create_daily_navs_table.sql
   ```

2. The table will be created with:
   - Proper schema with UUID primary key
   - Unique constraint on (scheme_code, date)
   - Row Level Security (RLS) enabled
   - Public SELECT policy for read access

## 🛠️ Installation

```bash
# Install dependencies
pip install -r requirements-nav.txt

# Or manually install
pip install requests pandas python-dotenv supabase
```

## 📊 Database Schema

```sql
CREATE TABLE daily_navs (
    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
    scheme_code TEXT NOT NULL,
    isin_growth TEXT,
    scheme_name TEXT NOT NULL,
    nav DECIMAL(10,4) NOT NULL,
    date DATE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(scheme_code, date)
);
```

## 🚀 Usage

### Manual Execution

```bash
# Run the parser
python amfi_nav_parser.py
```

### Automated Execution

The GitHub Action is configured to run daily at 9:00 PM IST (3:30 PM UTC):

```yaml
schedule:
  - cron: '30 15 * * *'  # 3:30 PM UTC = 9:00 PM IST
```

### Manual Trigger

You can also manually trigger the workflow from the GitHub Actions tab.

## 📈 Features Details

### Data Source
- **URL**: https://www.amfiindia.com/spages/NAVAll.txt
- **Format**: Pipe-delimited text file
- **Frequency**: Updated daily by AMFI

### Data Processing
1. **Download**: Fetches data with proper headers and timeout handling
2. **Parse**: Skips headers, handles pipe delimiters, validates data types
3. **Clean**: Removes invalid records, formats dates and NAV values
4. **Upload**: Uses UPSERT to prevent duplicates

### Error Handling
- Network timeout protection
- Data validation and cleaning
- Batch processing for large datasets
- Comprehensive logging at each step

## 🔐 Security

- **Row Level Security**: Enabled on `daily_navs` table
- **Public Access**: Read-only access for everyone
- **Service Role**: Required for INSERT/UPDATE operations
- **Environment Variables**: Sensitive data stored securely

## 📝 Logging

The script provides detailed logging:
- INFO: Normal operation progress
- WARNING: Non-critical issues (skipped records)
- ERROR: Critical failures

## 🚨 Troubleshooting

### Common Issues

1. **Network Timeout**: Check internet connection and AMFI website availability
2. **Invalid Data**: AMFI may have formatting issues in the source file
3. **Database Errors**: Verify Supabase credentials and table permissions
4. **Duplicate Records**: UPSERT logic should handle this automatically

### Debug Mode

Add additional logging by modifying the logging level:
```python
logging.basicConfig(level=logging.DEBUG)
```

## 📊 Monitoring

### GitHub Action Monitoring
- Automatic failure notifications via GitHub Issues
- Log file artifacts for 30 days
- Health check for AMFI website availability

### Manual Monitoring
```bash
# Check latest NAV date in database
python -c "
from amfi_nav_parser import AMFINAVParser
parser = AMFINAVParser()
print('Latest NAV date:', parser.get_latest_nav_date())
"
```

## 🔄 Maintenance

### Regular Tasks
- Monitor GitHub Action execution
- Check for AMFI website changes
- Review error logs periodically
- Update dependencies as needed

### Performance Optimization
- Batch size can be adjusted in `upload_to_supabase()` method
- Consider implementing caching for frequent requests
- Monitor Supabase query performance

## 📞 Support

For issues related to:
- **AMFI Data**: Contact AMFI directly
- **Script Issues**: Check logs and GitHub Issues
- **Database Problems**: Verify Supabase configuration

## 📄 License

This project is part of the PKB Data ecosystem and follows the same licensing terms.

---

**Note**: This project is completely independent of the Core Ledger project and uses separate Supabase credentials and database tables.
