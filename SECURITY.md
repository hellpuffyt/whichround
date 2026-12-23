# Security

Use GitHub's private vulnerability reporting: the **Security** tab of this repository, then
**Report a vulnerability**. Please do not open a public issue for it. Only the latest version gets
fixes.

whichround reads one JSON file that you name, or standard input, and prints a report. It opens no
network connection, writes no file, starts no program and has no dependencies at run time.

What counts as a security problem: a file that makes it do any of these things, that makes it print
terminal control characters, or that uses memory or time far beyond the size of the file.

Invoices are private. Do not attach real ones to an issue. A few invented lines that show the same
problem are enough.
