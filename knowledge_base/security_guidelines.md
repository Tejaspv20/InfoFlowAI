# Information Security Guidelines

## Data Classification

### Classification Levels
All company data must be classified into one of the following categories:

1. **Public** — Information intended for public distribution (marketing materials, press releases, public website content)
2. **Internal** — Information for internal use only, not harmful if disclosed but not intended for public (internal newsletters, org charts, general policies)
3. **Confidential** — Sensitive business information that could cause harm if disclosed (financial reports, strategic plans, employee personal data, client contracts)
4. **Restricted** — Highly sensitive information with strict access controls (trade secrets, encryption keys, authentication credentials, medical records)

### Handling Guidelines
| Classification | Storage | Sharing | Disposal |
|---------------|---------|---------|----------|
| Public | Any approved system | No restrictions | Standard deletion |
| Internal | Company systems only | Internal email/chat | Standard deletion |
| Confidential | Encrypted storage | Encrypted email, need-to-know | Secure deletion/shredding |
| Restricted | Encrypted, access-controlled | Encrypted, authorized personnel only | Certified destruction |

## Device Security

### Laptop Security
- Always lock your laptop when leaving your desk (Windows: Win+L, Mac: Ctrl+Cmd+Q)
- Enable full disk encryption (BitLocker for Windows, FileVault for Mac)
- Keep your operating system and applications updated
- Do not install unauthorized software
- Never leave your laptop unattended in public places
- Report lost or stolen devices to IT immediately (within 1 hour)

### Mobile Device Policy
- Company email on personal devices requires MDM (Mobile Device Management) enrollment
- Enable screen lock with PIN/biometric authentication
- Do not store confidential files on personal devices
- Enable remote wipe capability
- Keep devices updated to the latest OS version

### USB and External Media
- USB drives are disabled by default on company laptops
- Approved encrypted USB drives can be requested from IT for specific business needs
- Never use unknown or found USB drives
- External hard drives require IT approval

## Network Security

### Wi-Fi Usage
- Always connect to "TechNova-Secure" (WPA2-Enterprise) when in office
- Never connect to "TechNova-Guest" from company devices
- When working remotely, always use VPN
- Avoid using public Wi-Fi without VPN

### Email Security
- Do not click links or download attachments from unknown senders
- Report phishing emails by clicking the "Report Phish" button in Outlook
- Verify unusual requests from colleagues by phone or in person
- Do not use company email for personal purposes
- Check email headers when in doubt about sender authenticity

## Incident Reporting

### What to Report
Report any of the following to the Security team immediately:
- Suspected phishing emails or social engineering attempts
- Lost or stolen devices
- Unauthorized access to systems or data
- Suspicious software or system behavior
- Data breaches or leaks (even suspected)
- Tailgating or unauthorized physical access

### How to Report
1. **Urgent**: Call the Security Hotline at Ext. 9999 (24/7)
2. **Non-urgent**: Email security@company.internal
3. **Anonymous**: Use the anonymous reporting portal at https://report.company.internal
4. All incidents are acknowledged within 1 hour and investigated within 24 hours

### Incident Response Process
1. **Detection** — Incident is identified and reported
2. **Triage** — Security team assesses severity and impact
3. **Containment** — Immediate actions to limit damage
4. **Investigation** — Root cause analysis
5. **Remediation** — Fix the vulnerability and restore services
6. **Post-Mortem** — Lessons learned and process improvements

## Access Control

### Principle of Least Privilege
- Employees are granted only the minimum access needed for their role
- Access is reviewed quarterly by managers
- Access is revoked immediately upon role change or separation
- Shared accounts are prohibited
- Service accounts require documented approval and regular rotation

### Physical Access
- Always wear your ID badge visibly while in the office
- Do not share your badge or allow tailgating
- Report lost badges to Security immediately
- Visitor access requires pre-approval and escort at all times
- Restricted areas (server rooms, labs) require additional clearance

## Compliance Requirements

### Regulations We Follow
- **GDPR**: For handling EU citizen data
- **SOC 2 Type II**: For our cloud services
- **ISO 27001**: Information security management
- **HIPAA**: Where applicable for healthcare clients
- **PCI DSS**: For processing payment information

### Employee Responsibilities
- Complete annual security awareness training
- Follow the clean desk policy
- Report incidents promptly
- Protect credentials and never share passwords
- Use approved tools and channels for data handling
