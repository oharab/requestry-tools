# **Requestry Event Booking Scraper \- Requirements**

## **Overview**

This document outlines the requirements and final implementation details for a Python web scraper that logs into the Requestry admin system, extracts all event booking data including child details, and exports it to an Excel file with one tab per event.

## **Project Structure & Execution**

The project is structured as an installable Python package using a src layout.

### **Installation**

Dependencies are managed by uv and specified in pyproject.toml. Install them with:

uv pip install \-e .

### **Execution**

* **Credentials**: Set REQUESTRY\_USERNAME and REQUESTRY\_PASSWORD in a .env file in the project root.  
* **Running the Scraper**: Use the script entry point managed by uv:  
  uv run requestry

* **Command-Line Arguments**:  
  * \--dry-run: Executes the entire scraping process, including login and data parsing, but skips writing the final Excel file.  
  * \--log-level: Sets the logging level (e.g., INFO, DEBUG). Defaults to INFO.

## **Authentication & Environment**

* **Login URL**: https://requestryadmin.barnsley.gov.uk/Identity/Account/Login  
* **Credentials**: Read from environment variables REQUESTRY\_USERNAME and REQUESTRY\_PASSWORD  
* **Method**: Standard username/password form submission  
* **Session**: Maintain session cookies throughout the scraping process

## **Application Flow**

1. **Login** → Extract all events (including their dates) → Process each event → Export to Excel  
2. **Events URL**: https://requestryadmin.barnsley.gov.uk/Event  
3. **Event Booking URL Pattern**: https://requestryadmin.barnsley.gov.uk/EventBooking/Index/{event\_id}  
4. **Booking Details URL Pattern**: https://requestryadmin.barnsley.gov.uk/EventBooking/View/{booking\_id}

## **Data Structure & Requirements**

### **Event Data**

* Extract all events and their corresponding dates from the main events listing page (/Event).  
* Each event has a unique ID and date  
* Process ALL events every time (no filtering)

### **Event Details (from Event Booking Index page \- /EventBooking/Index/{event\_id})**

These details are found at the top of the Event Booking Index page and apply to all bookings within that event.

* **Event ID**: e.g., 48139  
* **Location**: e.g., Barnsley Gymnastics  
* **Date and Time**: e.g., Monday, 28 July 2025 and 09:30 to 13:30

### **Booking Categories**

Each event contains 4 booking lists:

* **Confirmed** bookings  
* **Pending** bookings  
* **Cancelled** bookings  
* **Waiting List** bookings

### **Booking Data (per booking, from Event Booking Index page table)**

* **Booking ID**: e.g., 108568  
* **Customer Name**: e.g., Mrs Mubarak Sazira Salim  
* **Ticket(s)**: e.g., 1  
* **Address**: e.g., 1B, REATON MEWS, INTAKE LANE, GAWBER, BARNSLEY, S75 2HY  
* **Email**: e.g., smsazira@gmail.com  
* **Phone Number**: e.g., 07469686664  
* **Booking Date**: e.g., 09/07/2025 18:21:51  
* **Booking Status**: (Determined by the tab the booking was found under: Confirmed/Pending/Cancelled/Waiting List)  
* **Paid Status**: (This is from the *individual booking view page*, not the index page table. Already covered in "Booking Data (per booking) from booking details page" below, but re-emphasizing its source.)

### **Booking Data (per booking, from individual booking view page \- /EventBooking/View/{booking\_id})**

* Booking ID (from booking details page) \- *This is a redundant field if already extracted from the index page, but can be used for verification.*  
* Customer Name (from "Applicant details" table)  
* Address (from "Applicant details" table)  
* Email (from "Applicant details" table)  
* Phone Number (from "Applicant details" table)  
* Booking DateTime (from booking details page)  
* Booking Status (from booking details page: Confirmed/Pending/Cancelled/Waiting List) \- *This should match the category from the index page.*  
* Paid Status (from "Applicant details" table)

### **Child Data (per child within booking)**

* Child Name (from "Attendee details" table)  
* Date of Birth (from "Attendee details" table)  
* Special Requirements (from "Attendee details" table)  
* Check In Time (from "Attendee details" table)  
* Attendee Data (from "Attendee Data" column \- structured key-value pairs):  
  * Free School Meals eligibility  
  * Free School Meals Code  
  * Benefit description  
  * School Type  
  * Emergency Contact Details  
  * Medical Needs/Medication  
  * Doctor Details  
  * Special Dietary Requirements  
  * Authorized Collection Names  
  * Special Educational Needs/EHCP  
  * Allergy Details  
  * Declaration Status

## **Technical Specifications**

### **Libraries & Tools**

* **HTTP Client**: httpx for session management and requests.  
* **Web Scraping**: beautifulsoup4 for HTML parsing.  
* **Excel Export**: pandas for creating the Excel file.  
* **Environment**: python-dotenv for environment variables.  
* **Logging**: loguru for structured logging.  
* **Error Handling**: Comprehensive logging and error recovery

### **Architecture Requirements**

* **Headless Operation**: No browser GUI required  
* **Session Management**: Maintain login session across all requests  
* **Rate Limiting**: Implement respectful delays between requests  
* **Error Recovery**: Handle network timeouts, missing data, and page structure changes

## **Output Requirements**

### **Excel File Structure**

* **Filename**: requestry\_bookings\_{timestamp}.xlsx  
* **Sheet Naming**: Each sheet named with the event date (format: YYYY-MM-DD or similar)  
* **Data Format**: One row per child, including all parent booking details

### **Row Structure (per child)**

Event\_Date | Event\_ID | Location | Event\_DateTime\_Start | Event\_DateTime\_End | Booking\_Status | Booking\_ID | Customer\_Name | Ticket\_Count | Address | Email | Phone | Booking\_DateTime | Paid\_Status | Child\_Name | Child\_DoB | Special\_Requirements | Check\_In\_Time | Free\_School\_Meals | Free\_School\_Meals\_Code | Benefit\_Description | School\_Type | Emergency\_Contact | Medical\_Needs | Doctor\_Details | Dietary\_Requirements | Authorized\_Collection | Special\_Educational\_Needs | Allergy\_Details | Declaration\_Status

Note: Event\_DateTime\_Start and Event\_DateTime\_End are derived from the "Date and time" field on the event booking index page.  
Note: Ticket\_Count is the "Ticket(s)" field from the booking table.

## **HTML Structure & Parsing Details**

### **Login Page Structure (/Identity/Account/Login)**

**CSRF Token Extraction**:

* CSS Selector: input\[name="\_\_RequestVerificationToken"\]  
* Extract value attribute for form submission  
* Token is required for all POST requests

**Login Form Fields**:

* Email Field: input\[name="Input.Email"\] (id="Input\_Email")  
* Password Field: input\[name="Input.Password"\] (id="Input\_Password")  
* Remember Me: input\[name="Input.RememberMe"\] (hidden, value="false")  
* CSRF Token: input\[name="\_\_RequestVerificationToken"\] (hidden)

**Form Submission**:

* Method: POST  
* Action: Same URL (/Identity/Account/Login)  
* Content-Type: application/x-www-form-urlencoded

### **Event Listing Page Structure (/Event)**

**Event Data Table**:

* CSS Selector: table.ui.celled.table.striped.table-fixed.clickable  
* Each row (\<tr\>) within the \<tbody\> represents an event.  
* **Event Name**: \<td\>\<strong\> tag content within the first \<td\>.  
* **Event Date**: Second \<td\> content. This will need parsing to extract the start date.  
* **Event ID**: Extracted from the href attribute of the "Bookings" link (\<a href="/EventBooking/Index/{event\_id}"\>) within the last \<td\>.

**Pagination**:

* The page displays 10 events per page.  
* Look for navigation buttons/links for "Next" and "Previous".  
* The "Next" button typically has a href attribute with a ?Page={page\_number} query parameter (e.g., \<a class="ui tiny button primary" href="?Page=2"\>Next\</a\>).  
* The total number of pages and results is indicated by a span like "Showing 10 of 16 results (page 1 of 2)".  
* The scraper **must** iterate through all available pages by following these "Next" links until no more pages are available (e.g., "Next" button is disabled or not present, or current page equals total pages).

### **Event Booking Index Page Structure (/EventBooking/Index/{event\_id})**

**Event Details (top section)**:

* This section contains details about the event itself, not individual bookings.  
* **Event ID**: Located within a div.two.wide.column under an h2.ui.sub.header "Event Id".  
  * Example: \<div class="two wide column"\> \<div class="ui vertical segment"\> \<h2 class="ui sub header"\>Event Id\</h2\> 48139 \</div\> \</div\>  
  * Extraction: Get the text directly after the h2 tag.  
* **Location**: Located within a div.two.wide.column under an h2.ui.sub.header "Location".  
  * Example: \<div class="two wide column"\> \<div class="ui vertical segment"\> \<h2 class="ui sub header"\>Location\</h2\> Barnsley Gymnastics \</div\> \</div\>  
  * Extraction: Get the text directly after the h2 tag.  
* **Date and Time**: Located within a div.two.wide.column under an h2.ui.sub.header "Date and time".  
  * Example: \<div class="two wide column"\> \<div class="ui vertical segment"\> \<h2 class="ui sub header"\>Date and time\</h2\> \<span class="ui-date"\> Monday, 28 July 2025 \<br\> 09:30 to 13:30 \</span\> \</div\> \</div\>  
  * Extraction: Get the text content of the span.ui-date element. This will need to be parsed into separate date and time (start/end) components.

**Booking Categories Tabs**:

* CSS Selector: div.ui.top.attached.tabular.menu contains the tabs.  
* Each div.item within this menu represents a booking category (e.g., "Confirmed bookings", "Pending bookings").  
* The data-tab attribute (e.g., data-tab="Bookings", data-tab="Pending-List") can be used to identify the corresponding content tab.

**Booking Data Table (within each tab)**:

* CSS Selector: table.ui.celled.table.striped.table-fixed.clickable  
* Each row (\<tr\>) within the \<tbody\> represents an individual booking.  
* **Columns (in order)**:  
  * **Booking ID**: First \<td\> content (e.g., 108568).  
  * **Name**: Second \<td\> content, specifically the \<strong\> tag (e.g., Mrs Mubarak Sazira Salim).  
  * **Ticket(s)**: Third \<td\> content (e.g., 1).  
  * **Address**: Fourth \<td\> content (e.g., 1B, REATON MEWS, INTAKE LANE, GAWBER, BARNSLEY, S75 2HY).  
  * **Email**: Fifth \<td\> content (e.g., smsazira@gmail.com).  
  * **Telephone**: Sixth \<td\> content (e.g., 07469686664).  
  * **Booking date**: Seventh \<td\> content (e.g., 09/07/2025 18:21:51).  
  * **View Link**: Eighth \<td\> contains the link to the individual booking view page (\<a href="/EventBooking/View/{booking\_id}"\>). The href attribute provides the booking\_id.

### **Booking Details Page Structure (/EventBooking/View/{booking\_id})**

**Booking Metadata (top of page)**:

* Booking ID: Extract from \<div class="two wide column"\> containing "Booking Id"  
* Booking Status: Extract from \<div class="two wide column"\> containing "Booking status" \- look for \<strong\> tag content  
* Booking Date: Extract from \<div class="three wide column"\> containing "Booking date"  
* **Event Date**: This is NOT reliably available on the booking page. It is extracted from the main /Event list page and passed through the process.

**Applicant Details Table**:

* CSS Selector: table.ui.celled.table.striped (first table)  
* Headers: Name, Address, Email, Phone number, Paid  
* Data: Single row in \<tbody\> \- extract all \<td\> values

**Attendee Details Table**:

* CSS Selector: table.ui.celled.table.striped (second table)  
* Headers: Name, Date of birth, Special requirement, Check in time, Attendee Data, Action  
* Multiple rows possible in \<tbody\> \- iterate through all \<tr\> elements

**Attendee Data Parsing**:

* Location: 5th column (\<td\>) in attendee table  
* Structure: Multiple \<span\> pairs with question and answer  
* Pattern: \<span\>Question:\</span\> \<span style="color:darkblue"\>Answer\</span\> \<br /\>  
* Extract all question-answer pairs for comprehensive data capture

**Key Attendee Data Fields** (parse from span pairs):

* "Does this child receive means-tested free school meals?"  
* "Free school meals code"  
* "Please tell us why this child would benefit from attending the club"  
* "Type of school this child attends"  
* "Emergency contact details (name and phone number)"  
* "Details of any medical needs / medication"  
* "Doctor details (name and phone number)"  
* "Special dietary requirement details"  
* "Names of people authorised to collect this child from the club"  
* "Details of any special educational needs and if this child has an EHCP"  
* "Allergy details"  
* "Declaration"

### **Login Process**

1. GET login page (https://requestryadmin.barnsley.gov.uk/Identity/Account/Login)  
2. Extract \_\_RequestVerificationToken from hidden input field  
3. POST credentials to the login page along with the extracted token.  
   * Input.Email: username from environment variable  
   * Input.Password: password from environment variable  
   * \_\_RequestVerificationToken: extracted token value  
4. **Verify successful login**: A successful login is determined by checking for the presence of "Sign out" text in the HTML of the response page.  
5. Store session cookies from the httpx client for all subsequent requests.

### **Login Form Details**

* **Form Method**: POST  
* **Form Action**: Same page (/Identity/Account/Login)  
* **Required Fields**:  
  * Input.Email (type="email", id="Input\_Email")  
  * Input.Password (type="password", id="Input\_Password")  
  * Input.RememberMe (hidden input with value="false")  
  * \_\_RequestVerificationToken (hidden input with CSRF token)  
* **Form Reveal**: Login form is initially hidden \- may need to click reveal button or submit directly  
* **Success Indicator**: Successful login redirects to events page or dashboard

### **Data Extraction Workflow**

1. Navigate to events listing page (/Event).  
2. **Implement pagination**:  
   * Loop through all pages by identifying and following "Next" page links (e.g., using a.ui.tiny.button.primary where href contains ?Page=).  
   * Stop when there is no "Next" link or when the current page number exceeds the total number of pages indicated (e.g., "page 1 of 2").  
3. For each event on each page:  
   * Extract event IDs and dates.  
   * Navigate to event booking page (/EventBooking/Index/{event\_id}).  
   * **Extract Event ID, Location, Date and Time from the top section of this page.**  
   * Iterate through each booking category tab (Confirmed, Pending, Cancelled, Waiting List).  
   * For each booking in the table within the active tab:  
     * Extract booking ID, Customer Name, Ticket(s), Address, Email, Telephone, and Booking date.  
     * Determine Booking Status based on the current tab.  
     * Navigate to individual booking details page (/EventBooking/View/{booking\_id}).  
     * Extract remaining booking metadata (Paid Status, etc.) and all attendee details.  
     * Parse attendee data spans for each child.  
     * Combine all extracted event, booking, and child data for Excel rows.

### **Parsing Functions Required**

1. **extract\_csrf\_token()**: Extract \_\_RequestVerificationToken from login page  
2. **perform\_login()**: Submit login form with credentials and token  
3. **verify\_login\_success()**: Check if login was successful (redirect or page content)  
4. **parse\_event\_listing\_page()**: Extract all event IDs and dates from the current events page, and identify the next page URL for pagination.  
5. **parse\_event\_booking\_index\_page()**: New function to extract event-level details (ID, Location, Date/Time) and iterate through booking tables.  
6. **parse\_booking\_table\_row()**: Extract booking ID, name, tickets, address, email, telephone, booking date from a single row in the booking table on the index page.  
7. **parse\_booking\_view\_page()**: Function to parse the /EventBooking/View/{booking\_id} page.  
8. **parse\_booking\_metadata()**: Extract booking ID, status, date from top section (from /EventBooking/View)  
9. **parse\_applicant\_details()**: Extract name, address, email, phone, paid from first table (from /EventBooking/View)  
10. **parse\_attendee\_details()**: Extract basic child info from second table (from /EventBooking/View)  
11. **parse\_attendee\_data()**: Parse the complex span structure in attendee data column (from /EventBooking/View)  
12. **extract\_span\_pairs()**: Helper to extract question-answer pairs from attendee data

### **Error Handling Requirements**

* **Network Errors**: Retry with exponential backoff  
* **Missing Data**: Log warnings but continue processing. The script is designed to be resilient to parsing failures for individual fields and will not crash.  
* **Page Structure Changes**: Graceful degradation with detailed error logging  
* **Authentication Failures**: Clear error messages and exit gracefully

### **Data Validation**

* Verify all expected fields are present  
* Handle empty/null values appropriately  
* Validate date formats  
* Check for duplicate bookings/children

## **Configuration & Logging**

### **Environment Variables**

REQUESTRY\_USERNAME=your\_username  
REQUESTRY\_PASSWORD=your\_password

### **Logging Requirements**

* INFO level: Progress updates (events processed, bookings found)  
* WARNING level: Missing data or minor issues  
* ERROR level: Critical failures or authentication issues  
* DEBUG level: Detailed request/response information

### **Output Logging**

* Total events processed  
* Total bookings found per category (Confirmed, Pending, etc.)  
* Total children records extracted  
* Processing time and performance metrics  
* A detailed summary is printed to the console upon completion.

## **Performance Considerations**

* **Concurrent Processing**: Currently, requests are made sequentially.  
* **Memory Management**: Process events in batches if dataset is large  
* **Request Throttling**: 1-2 second delays between requests to avoid rate limiting  
* **Progress Tracking**: Console output showing current progress

## **Testing & Validation**

* **Dry Run Mode**: Option to test without writing Excel file  
* **Sample Data**: Test with known event IDs first  
* **Data Integrity**: Verify row counts match expected bookings  
* **Unit Tests**: The tests directory contains unit tests for the parsing logic using a sample HTML file. Run tests with:  
  uv run pytest

## **Dependencies**

httpx\>=0.27.0  
beautifulsoup4\>=4.11.0  
python-dotenv\>=0.19.0  
pandas\>=2.2.0  
loguru\>=0.7.2

## **Success Criteria**

* Successfully logs into Requestry system  
* Extracts all events without manual intervention, *including all events across multiple pagination pages*.  
* Extracts all event-level details (ID, Location, Date and Time) from the event booking index page.  
* Extracts all individual booking details (ID, Name, Ticket(s), Address, Email, Telephone, Booking Date) from the booking tables on the event booking index page.  
* Processes all booking categories for each event  
* Generates properly formatted Excel file with one tab per event  
* Handles errors gracefully without crashing  
* Completes full run in reasonable time (\< 30 minutes for typical dataset)

## **Future Enhancements (Not Required Initially)**

* Scheduling capability (cron job compatible)  
* Incremental updates (only new/changed data)  
* Email notifications on completion  
* Data comparison reports between runs  
* Export to other formats (CSV, JSON)

**Note**: This is a one-time processing script initially. All events should be processed every time it runs. The system should be robust enough to handle the full dataset without manual intervention