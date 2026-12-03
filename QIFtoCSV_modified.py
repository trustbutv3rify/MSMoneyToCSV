###############################################################################
###                                                                         ###
### Typical Use:  Takes the Loose exported QIF files from MS Money and      ###
###               converts them to CSV files for import into PowerBI        ###
###               Modified to allow function calls as well as standalone    ###
###               GUI                                                       ###
###                                                                         ###
###                                         trustbutv3rify - 2026/12/03     ###
###############################################################################
import os
import csv
import tkinter as tk
from tkinter import filedialog


SUMMARY_HEADERS = [
    'Transaction ID', 'Date', 'Amount', 'Payee', 'Memo',
    'Category', 'Transaction Type', 'Security Name',
    'Price', 'Quantity'
]

DETAIL_HEADERS = [
    'Transaction ID', 'Date', 'Payee', 'Transaction Memo',
    'Parent Category', 'Parent Amount',
    'Split Index', 'Split Category', 'Split Memo', 'Split Amount',
    'Transaction Type', 'Security Name', 'Price', 'Quantity',
    'Is Split'
]


def parse_qif_transactions(qif_lines):
    """Parse QIF records, preserving all split fields."""

    transactions = []
    transaction = None

    def new_transaction():
        return {
            'date': '',
            'amount': '',
            'payee': '',
            'memo': '',
            'category': '',
            'transaction_type': '',
            'security_name': '',
            'price': '',
            'quantity': '',
            'splits': []
        }

    def finish_transaction():
        nonlocal transaction

        if transaction is not None:
            transactions.append(transaction)
            transaction = None

    for raw_line in qif_lines:
        line = raw_line.strip()

        if not line:
            continue

        if line == '^':
            finish_transaction()
            continue

        # QIF account/section headers are not transactions.
        if line.startswith('!'):
            continue

        # A transaction starts with a date field.
        if line.startswith('D') and transaction is None:
            transaction = new_transaction()

        if transaction is None:
            continue

        field = line[0]
        value = line[1:].strip()

        if field == 'D':
            transaction['date'] = value

        elif field == 'T':
            transaction['amount'] = value.replace(',', '')

        elif field == 'P':
            transaction['payee'] = value

        elif field == 'M':
            transaction['memo'] = value

        elif field == 'L':
            transaction['category'] = value

        elif field == 'N':
            transaction['transaction_type'] = value

        elif field == 'Y':
            transaction['security_name'] = value

        elif field == 'I':
            transaction['price'] = value.replace(',', '')

        elif field == 'Q':
            transaction['quantity'] = value.replace(',', '')

        elif field == 'S':
            # Start a new split.
            transaction['splits'].append({
                'category': value,
                'memo': '',
                'amount': ''
            })

        elif field == 'E':
            # E belongs to the most recently encountered split.
            if transaction['splits']:
                transaction['splits'][-1]['memo'] = value

        elif field == '$':
            # $ belongs to the most recently encountered split.
            if transaction['splits']:
                transaction['splits'][-1]['amount'] = value.replace(',', '')

    # Handle a final transaction without a trailing ^.
    finish_transaction()

    return transactions


def normalize_investment_transaction(transaction):
    """Preserve the existing sell-sign convention."""

    if transaction['transaction_type'].lower() == 'sell':
        if transaction['amount']:
            transaction['amount'] = str(
                -abs(float(transaction['amount']))
            )

        if transaction['quantity']:
            transaction['quantity'] = str(
                -abs(float(transaction['quantity']))
            )


def convert_qif_to_csv(qif_file_path, csv_file_path, mode='summary'):
    """Convert QIF to either summary or detailed CSV."""

    if mode not in ('summary', 'detailed'):
        raise ValueError("Mode must be 'summary' or 'detailed'")

    with open(qif_file_path, 'r', encoding='latin-1') as qif_file:
        transactions = parse_qif_transactions(qif_file.readlines())

    headers = SUMMARY_HEADERS if mode == 'summary' else DETAIL_HEADERS

    with open(csv_file_path, 'w', newline='', encoding='utf-8-sig') as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=headers)
        writer.writeheader()

        for transaction_id, t in enumerate(transactions, start=1):
            normalize_investment_transaction(t)

            if mode == 'summary':
                writer.writerow({
                    'Transaction ID': transaction_id,
                    'Date': t['date'],
                    'Amount': t['amount'],
                    'Payee': t['payee'],
                    'Memo': t['memo'],
                    'Category': t['category'],
                    'Transaction Type': t['transaction_type'],
                    'Security Name': t['security_name'],
                    'Price': t['price'],
                    'Quantity': t['quantity']
                })

            else:
                # A transaction without splits still gets one row.
                if not t['splits']:
                    writer.writerow({
                        'Transaction ID': transaction_id,
                        'Date': t['date'],
                        'Payee': t['payee'],
                        'Transaction Memo': t['memo'],
                        'Parent Category': t['category'],
                        'Parent Amount': t['amount'],
                        'Split Index': '',
                        'Split Category': '',
                        'Split Memo': '',
                        'Split Amount': '',
                        'Transaction Type': t['transaction_type'],
                        'Security Name': t['security_name'],
                        'Price': t['price'],
                        'Quantity': t['quantity'],
                        'Is Split': False
                    })

                else:
                    for split_index, split in enumerate(t['splits'], start=1):
                        writer.writerow({
                            'Transaction ID': transaction_id,
                            'Date': t['date'],
                            'Payee': t['payee'],
                            'Transaction Memo': t['memo'],
                            'Parent Category': t['category'],
                            'Parent Amount': t['amount'],
                            'Split Index': split_index,
                            'Split Category': split['category'],
                            'Split Memo': split['memo'],
                            'Split Amount': split['amount'],
                            'Transaction Type': t['transaction_type'],
                            'Security Name': t['security_name'],
                            'Price': t['price'],
                            'Quantity': t['quantity'],
                            'Is Split': True
                        })

def select_output_mode():
    """Display a GUI to select the QIF conversion mode."""

    selected_mode = {'value': None}

    root = tk.Tk()
    root.title("QIF to CSV Converter")
    root.resizable(False, False)

    mode_var = tk.StringVar(value='summary')

    tk.Label(
        root,
        text="Select CSV Output Format",
        font=('Arial', 11, 'bold')
    ).pack(padx=20, pady=(15, 10))

    tk.Radiobutton(
        root,
        text="Summary - One row per transaction",
        variable=mode_var,
        value='summary'
    ).pack(anchor='w', padx=25, pady=3)

    tk.Radiobutton(
        root,
        text="Detailed - One row per split",
        variable=mode_var,
        value='detailed'
    ).pack(anchor='w', padx=25, pady=3)

    def confirm():
        selected_mode['value'] = mode_var.get()
        root.destroy()

    def cancel():
        root.destroy()

    button_frame = tk.Frame(root)
    button_frame.pack(pady=15)

    tk.Button(
        button_frame,
        text="Continue",
        command=confirm,
        width=12
    ).pack(side='left', padx=5)

    tk.Button(
        button_frame,
        text="Cancel",
        command=cancel,
        width=12
    ).pack(side='left', padx=5)

    root.protocol("WM_DELETE_WINDOW", cancel)
    root.mainloop()

    return selected_mode['value']

def main(qif_files=None, csv_dir=None, mode='summary'):
    
    root = tk.Tk()
    root.withdraw()
    
    if qif_files is None:
    # Standalone execution: allow the user to select the output mode.
    # Imported execution: use the mode passed by the calling application.

        mode = select_output_mode()

        if mode is None:
            print("Conversion cancelled.")
            return

        qif_file_paths = filedialog.askopenfilenames(
            title="Select one or more QIF files to convert",
            filetypes=[("QIF files", "*.qif"), ("All files", "*.*")]
        )

        if not qif_file_paths:
            print("No files selected. Exiting.")
            return

        csv_dir = filedialog.askdirectory(
            title="Select output directory for CSV files"
        )

        if not csv_dir:
            print("No output directory selected. Exiting.")
            return

        qif_files = qif_file_paths

    elif csv_dir is None:
        raise ValueError(
            "CSV directory must be provided when passing QIF files directly"
        )

    if mode not in ('summary', 'detailed'):
        raise ValueError("Mode must be 'summary' or 'detailed'")

    os.makedirs(csv_dir, exist_ok=True)

    for qif_file in qif_files:
        base_name = os.path.splitext(os.path.basename(qif_file))[0]
        suffix = '_Detailed' if mode == 'detailed' else ''

        csv_file_path = os.path.join(
            csv_dir, base_name + suffix + '.csv'
        )

        try:
            convert_qif_to_csv(qif_file, csv_file_path, mode=mode)
            print(f"Conversion complete: {os.path.basename(csv_file_path)}")

        except Exception as e:
            print(f"Error converting {os.path.basename(qif_file)}: {e}")

    print("\nAll conversions complete.")


if __name__ == "__main__":
    main()