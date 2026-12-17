# Trackofy Admin Panel --- Functional Explanation

## 1. Overview

The **Trackofy Admin Panel** is a standalone administrative application
used to manage the platform's commercial configuration, users, devices,
documentation, and operational data. It uses a separate administrative
login/access context from the regular Trackofy application.

### Main Navigation

The top navigation contains:

-   Dashboard
-   Tax
-   Plan
-   User
-   Device
-   Configuration
-   Menu

Global header controls include dark/light mode, notifications, and the
administrator profile menu.

------------------------------------------------------------------------

## 2. Dashboard

The Dashboard provides a high-level operational view of the Trackofy
ecosystem.

### KPI Cards

The supplied screenshot shows:

  KPI                    Example value
  -------------------- ---------------
  Total Devices               4,82,702
  Assigned Devices            1,93,606
  Unassigned Devices          3,97,411
  Total Dealer                     292
  Total End User                26,555
  Direct End User                  450

Cards can also display trend/change information such as percentage
movement versus the previous 30 days.

### User Utilization

Shows dealer/end-user device distribution:

-   Dealers with Devices
-   Dealers without Devices
-   Users with Devices
-   Users without Devices
-   Distribution visualization
-   View Detailed Distribution

### Device Utilization

Shows inventory versus assignment status through:

-   Total Devices
-   Unassigned
-   User Assigned
-   Dealer Assigned
-   Donut chart
-   Distribution percentages
-   Informational/warning message

### Device Expiry Overview

Provides:

-   Total expired devices
-   Expiring devices
-   Donut chart
-   Time range such as Next 30 Days
-   View Details action
-   Renewal warning

### Renewal Risk

Displays dealers with devices approaching expiry using:

-   Dealer names
-   Expiring/total device counts
-   Progress indicators
-   Time-range selector
-   View Expiring Devices

### Network Hierarchy

Represents the organization across:

-   Dealers
-   Sub-dealers
-   End users
-   Dealer-level device counts
-   Expandable hierarchy
-   View Detailed Distribution

### Action Center

Highlights items requiring attention, including examples visible in the
screenshot:

-   Devices never connected since assignment
-   Already expired devices
-   Devices expiring within 30 days
-   Devices offline for more than 24 hours

Items can be Critical or Warning and provide a View action.

### Live Devices

Provides connectivity information such as:

-   Online
-   Not reporting
-   Reporting total
-   Offline
-   Never connected
-   Expired
-   Inactive

### Top Performing Dealers

Shows dealer-level utilization with:

-   S.No
-   Dealer
-   Active Devices
-   Utilization
-   Top-N selector
-   View All Dealers

### Growth

Compares current values with the previous month for:

-   Devices
-   Dealers
-   End Users
-   Counts and percentage changes

### Quick Actions

Provides shortcuts for:

-   Add Device
-   Bulk Upload Device
-   Create Dealer
-   Create User
-   Create Plan
-   Search Device

------------------------------------------------------------------------

## 3. Tax

The Tax module manages tax profiles applied to plans and invoices.

### Create Tax Form

The left-side form contains:

-   Tax Name --- required
-   Percent --- required
-   Create Tax

### Tax List

The table contains:

-   S.No
-   Tax
-   Percent
-   Edit
-   Delete

### Table Controls

-   Export
-   Search
-   Clear Filter
-   Settings for selecting/unselecting columns

### Tax Workflow

1.  Enter tax name.
2.  Enter percentage.
3.  Create tax.
4.  Verify it in the list.
5.  Edit when required.
6.  Delete when required.

**Screenshot observation:** the supplied table contains negative
percentage values, so percentage-boundary validation is an important
area to verify.

------------------------------------------------------------------------

## 4. Plan

Plan contains:

1.  Create Plan
2.  Manage Plan

### Create Plan

The Create Plan page contains a Menu List where modules such as Home,
Dashboard, Unit, Tracking, Reports, Settings, Administrator, CAN, and
Video Telematics can be selected/configured with costs.

Plan details include:

-   Plan Name --- required
-   Bill Type --- required
-   Currency --- required
-   Selling Amount --- required
-   Description

Payment types shown include:

-   Monthly
-   Quarterly
-   Half Yearly
-   Yearly

Each selected payment type can have an amount.

### Manage Plan

Shows created plans in a table with the common controls:

-   Export
-   Search
-   Clear Filter
-   Column settings
-   Pagination

------------------------------------------------------------------------

## 5. User

User contains:

1.  Manage Dealer
2.  Manage User

### Manage Dealer

The dealer list contains fields such as:

-   S.No
-   Name
-   Username
-   Company
-   Domain
-   GST No
-   PAN No
-   Email
-   Billing Address
-   Plan
-   Device
-   View Devices
-   Actions
-   Status/control toggle

### Create Dealer

Create Dealer is a two-step workflow.

#### Step 1 --- Personal Information

-   First Name --- required
-   Last Name
-   Email --- required
-   Mobile --- required
-   WhatsApp number: Yes/No
-   Next

#### Step 2 --- Billing Information

**Company Details**

-   Company Name --- required
-   Company Identification/GST No
-   PAN No/ID Proof

**Address**

-   Address --- required
-   Country --- required
-   State --- required
-   City --- required
-   PIN Code

**Billing Address**

-   Billing Address --- required
-   Country --- required
-   State --- required
-   City --- required
-   PIN Code --- required
-   Copy-address control

**Plan & Payment**

-   Plan --- required
-   Payment Type --- required
-   Tax --- required
-   Currency --- required
-   Timezone --- required
-   Sales Person Name
-   Sales Person Contact
-   White Label

Final action: Create Dealer.

### Manage User

The user list shown in the screenshots contains:

-   S.No
-   Name
-   Username
-   Company Name
-   Mobile
-   Email
-   Timezone
-   Plan
-   Device
-   View Devices

The page supports large datasets, search/export/clear controls,
pagination, and user creation.

------------------------------------------------------------------------

## 6. Device

The Device module contains:

1.  Add Device
2.  Bulk Upload Device
3.  Manage Device
4.  Migrate Device
5.  Device Distribution
6.  Unassign Device
7.  Device Expiry
8.  Search Device

### Add Device

Fields shown:

-   User Type --- required
-   IMEI --- required
-   Serial No --- required
-   Device Model --- required
-   Mobile --- required
-   Mobile 2
-   Protocol --- required
-   Port No --- required
-   Assign Device

The screenshot demonstrates inline validation for an empty required
Protocol field.

### Bulk Upload Device

Provides:

-   Download Format
-   User Type --- required
-   Protocol --- required
-   Port No --- required
-   Upload Device

The page instructs administrators to use specified CSV templates for
assigning devices to users and dealers.

Workflow:

``` text
Download CSV
    ↓
Prepare data
    ↓
Select User Type
    ↓
Select Protocol
    ↓
Enter Port
    ↓
Upload Device
    ↓
Validate/Process
```

### Manage Device

Provides a device table using the common Admin Panel controls such as
search, export, clear, pagination, and device actions.

### Migrate Device

Migration tabs shown are:

-   End User To End User
-   Dealer To Dealer
-   Rollback device from End User
-   Rollback device from Dealer

End User To End User contains:

-   End User --- required
-   Migrate To End User --- required
-   Remark --- required
-   Migrate Devices

### Device Distribution

Contains:

-   Device Distribution
-   Live Devices

The distribution view shows:

-   Total Devices
-   Assign Devices
-   Unassign Devices
-   Total Dealers
-   Total End Users

It also provides filters for:

-   All
-   Dealers
-   Users

The supplied Unassigned Devices table contains:

-   S.No
-   Company Name
-   IMEI
-   Addition Date

and provides export, search, clear, and pagination.

### Unassign Device

Provides the administrative workflow for removing a device association
from its current user/dealer allocation.

### Device Expiry

Contains two device lists:

-   Expiring Devices
-   Expired Devices

This separates devices approaching expiry from devices that have already
expired.

### Search Device

Provides direct lookup using identifiers such as:

-   IMEI
-   Mobile
-   Vehicle number

It includes a search input and Clear action.

------------------------------------------------------------------------

## 7. Configuration

Configuration contains:

1.  Manage Brand
2.  Manage Model
3.  Documentation

### Manage Brand

Maintains the brand master list and provides an Add Brand form. The page
follows the common list/form pattern with search, export, clear,
pagination, and applicable edit/delete actions.

### Manage Model

Maintains the model master list and provides a form to create new
models. It follows the same general table/form pattern as Manage Brand.

### Documentation

The documentation area contains:

-   Category
-   Tag
-   Documentation Guide

#### Category List

The supplied screenshot shows:

-   S.No
-   Category Name
-   Slug
-   Icon
-   Order
-   Status
-   Description
-   Created At
-   Action

Actions include adding a child/subcategory, viewing hierarchy, editing,
and deleting.

#### Create Category

Fields:

-   Category Name --- required
-   Slug --- required
-   Icon
-   Sort Order --- required
-   Status --- required
-   Description

Actions:

-   Cancel
-   Create

### Menu List

The Menu List contains configurable application menu definitions. The
supplied screenshot shows entries such as:

-   Home
-   Dashboard
-   Unit
-   Tracking
-   Reports
-   Settings
-   Administrator
-   CAN
-   Video Telematics

Each menu can have an associated cost.

### Create Menu

Fields:

-   Menu Name --- required
-   Category --- required
-   Alias --- required
-   Icon --- required
-   URL --- required
-   Cost --- required
-   Order --- required

Action: Create Menu.

The menu list supports search, export, delete, and create-menu
operations.

------------------------------------------------------------------------

## 8. Profile and Account Management

Clicking the top-right profile icon opens:

-   My Profile
-   Support & Complain
-   Change Password
-   Sign Out

### My Profile

The profile page contains:

-   Profile photo with update control
-   Administrator/company name
-   Company information
-   Address
-   Website and social channels
-   Contact Information
-   Billing & Information

### Overview

The profile overview displays cards for:

-   Total Devices
-   Assign Devices
-   Unassign Devices
-   Total Dealers
-   Total End Users
-   Plan

### Contact Information

Contains:

-   Mobile
-   Email
-   Current Address

Editable fields have edit controls.

### Billing Information

Contains:

-   GST Number
-   PAN Number
-   Billing Address

### Update Profile

The update form contains:

**Basic**

-   Name --- required
-   PAN --- required
-   GST --- required

**Address**

-   Address --- required
-   PIN Code --- required
-   City --- required
-   State --- required
-   Country --- required

**Billing Address**

-   Billing Address --- required
-   PIN Code --- required
-   City --- required
-   State --- required
-   Country --- required

A copy-address control is available.

### Website & Social Channels

The profile shows links for:

-   Instagram
-   Facebook
-   LinkedIn
-   Twitter

------------------------------------------------------------------------

## 9. Global UI Features

### Dark/Light Mode

The header provides a theme control for switching between dark and light
modes.

### Notifications

A notification icon is available for administrative notifications.

### Profile Menu

The account menu provides profile, support, password, and sign-out
operations.

------------------------------------------------------------------------

## 10. Common Table Functionality

Across the Admin Panel, tables repeatedly use the following controls:

-   Export
-   Search
-   Clear
-   Column settings
-   Pagination

Pagination can include:

-   First page
-   Previous page
-   Page numbers
-   Next page
-   Last page
-   Page-size selector

This is particularly important because screenshots show very large
datasets, including 26,634 end users and 397,411 unassigned devices.

------------------------------------------------------------------------

## 11. Common Form Functionality

The Admin Panel uses a consistent form pattern:

-   Required fields marked with `*`
-   Text fields
-   Numeric fields
-   Dropdowns
-   Textareas
-   Checkboxes
-   Radio buttons
-   Toggle controls
-   Inline validation
-   Primary/secondary action buttons

Forms can appear as full-page forms, cards, modal dialogs, or multi-step
workflows.

------------------------------------------------------------------------

## 12. CRUD Pattern

Many administrative entities follow:

``` text
Create
  ↓
List / Read
  ↓
Search / Filter
  ↓
Edit / Update
  ↓
Delete
```

Examples include:

-   Tax
-   Plans
-   Dealers
-   Users
-   Devices
-   Brands
-   Models
-   Categories
-   Menus

Some entities additionally have status activation/deactivation controls.

------------------------------------------------------------------------

## 13. Device Lifecycle

The Device module represents a broad device lifecycle:

``` text
Add Device
     ↓
Assign Device
     ├── Bulk Upload
     ↓
Manage Device
     ├── Migrate
     ├── Distribute
     └── Unassign
     ↓
Expiry Monitoring
     ↓
Search / Review
```

------------------------------------------------------------------------

## 14. User, Dealer and Device Relationships

The Admin Panel manages relationships between:

-   Dealers
-   Sub-dealers
-   End Users
-   Devices

Dashboard and Device Distribution data expose these relationships
through assigned/unassigned counts and organizational hierarchy.

The screenshots also show device allocation from both dealer and user
perspectives.

------------------------------------------------------------------------

## 15. Documentation Hierarchy

The documentation area supports hierarchical content organization:

``` text
Category
   ↓
Subcategory
   ↓
Documentation/Menu Structure
```

Category records can expose actions for adding child records and viewing
hierarchy.

------------------------------------------------------------------------

## 16. Overall Functional Structure

``` text
Admin Panel
│
├── Dashboard
│   ├── KPI Metrics
│   ├── User Utilization
│   ├── Device Utilization
│   ├── Device Expiry Overview
│   ├── Renewal Risk
│   ├── Network Hierarchy
│   ├── Action Center
│   ├── Live Devices
│   ├── Top Performing Dealers
│   ├── Growth
│   └── Quick Actions
│
├── Tax
│   ├── Create Tax
│   └── Tax List
│
├── Plan
│   ├── Create Plan
│   └── Manage Plan
│
├── User
│   ├── Manage Dealer
│   │   └── Create Dealer
│   └── Manage User
│       └── Create User
│
├── Device
│   ├── Add Device
│   ├── Bulk Upload Device
│   ├── Manage Device
│   ├── Migrate Device
│   ├── Device Distribution
│   ├── Unassign Device
│   ├── Device Expiry
│   └── Search Device
│
├── Configuration
│   ├── Manage Brand
│   ├── Manage Model
│   └── Documentation
│       ├── Category
│       ├── Tag
│       ├── Documentation Guide
│       └── Menu List
│
└── Account
    ├── My Profile
    ├── Support & Complain
    ├── Change Password
    ├── Theme
    ├── Notifications
    └── Sign Out
```

------------------------------------------------------------------------

## 17. Screenshot-Based UI/UX Notes

The supplied screenshots show a consistent Trackofy administrative
design:

-   Blue/white visual theme
-   Card-based dashboard
-   Rounded form controls
-   Blue primary action buttons
-   Light table headers
-   Icon-based row actions
-   Status indicators
-   Modal forms
-   Multi-step forms
-   Large-data pagination
-   Search/export/clear controls
-   Column visibility settings
-   Hierarchical views
-   Responsive-looking table/form layouts

The screenshots also reveal test-like data in some screens, including
negative tax percentages and malformed profile values. These are
**observations from the supplied screenshots**, not assumptions about
the intended business rules.

------------------------------------------------------------------------

## 18. Suggested Functional Testing Coverage

Based strictly on the supplied UI, the main testing areas are:

### Authentication

-   Standalone Admin login
-   Session handling
-   Logout
-   Access control

### Dashboard

-   KPI values
-   Data consistency
-   Trend calculations
-   Drill-down links
-   Quick actions
-   Large-number formatting

### Tax

-   Create
-   Validation
-   Duplicate handling
-   Edit
-   Delete
-   Search
-   Export
-   Column visibility

### Plan

-   Plan creation
-   Menu/module selection
-   Payment types
-   Amounts
-   Currency
-   Bill type
-   Manage Plan

### Users

-   Dealer creation
-   User creation
-   Multi-step validation
-   Address copy
-   Plan/tax/payment selection
-   Search/export/pagination

### Devices

-   Add
-   Assignment
-   Bulk CSV upload
-   CSV validation
-   Migration
-   Rollback
-   Distribution
-   Unassignment
-   Expiry
-   Search

### Configuration

-   Brand CRUD
-   Model CRUD
-   Category CRUD
-   Hierarchy
-   Documentation
-   Menu CRUD
-   Ordering/status

### Profile

-   Profile image
-   Mobile/email
-   Company details
-   Address
-   Billing address
-   Social channels
-   Password change
-   Logout

### Global UI

-   Dark/light mode
-   Notifications
-   Responsive behavior
-   Search
-   Pagination
-   Export
-   Validation messages
-   Modal behavior
-   Navigation consistency

------------------------------------------------------------------------

## 19. Summary

The Trackofy Admin Panel acts as the administrative control layer for:

-   Commercial configuration
-   Tax profiles
-   Plans
-   Dealers
-   End users
-   Devices
-   Device assignment and migration
-   Device expiry
-   Device master data
-   Documentation
-   Application menus
-   Administrator profile

The interface is primarily built around two reusable patterns:

1.  **Dashboard/card-based analytics**
2.  **Form + data-table administration**

The Device and User areas manage the core operational entities, Tax and
Plan manage commercial configuration, Configuration manages
master/documentation data, and Profile provides administrator account
management.
