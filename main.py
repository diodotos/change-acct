import argparse
import curses
import os
from pathlib import Path
import google.cloud.firestore as fs
from dotenv import load_dotenv, set_key
from typing import List, Dict, Any, Optional, TypeAlias

Company: TypeAlias = Dict[str, Any]
User: TypeAlias = Dict[str, Any]

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("company", "user"),
        default="company",
        help="Selection mode: 'company' (default) or 'user'.",
    )
    return parser.parse_args()

def _init() -> None:
    global db, c_ref, u_ref, dotenv_path
    db = fs.Client()
    c_ref = db.collection("companies")
    u_ref = db.collection("users")
    dotenv_path = Path(__file__).parent / ".env"
    if not dotenv_path.exists():
        with open(dotenv_path, "w") as f:
            f.write("\n")

def query_for_company_name(name: str) -> List[Company]:
    cands: List[Company] = []
    for c in c_ref.stream():
        c_name: str = c.get("name")
        if name.lower() in c_name.lower():
            c_dict: Company = c.to_dict()
            c_dict["id"] = c.id
            cands.append(c.to_dict())
    return cands

def query_for_user_name(name: str) -> List[User]:
    cands: List[User] = []
    for u in u_ref.stream():
        u_name: str = u.get("name")
        if name.lower() in u_name.lower():
            u_dict: User = u.to_dict()
            u_dict["id"] = u.id
            cands.append(u.to_dict())
    return cands

def main(query_term: str) -> None:
    args = parse_args()
    _init()
    if args.mode == "company":
        # See if current user information is defined
        load_dotenv(dotenv_path)
        curr_user_id: Optional[str] = os.getenv("CURRENT_USER")
        if not curr_user_id:
            print("Error: CURRENT_USER is not set. Run this script in `user` mode:\n\n\tchange-acct --mode user\n")
            return
        
        # Get current user information
        curr_user_ref: fs.DocumentReference = u_ref.document(curr_user_id)
        curr_user_snap: fs.DocumentSnapshot = curr_user_ref.get()
        if not curr_user_snap.exists:
            print(f"Error: User {curr_user_id} does not exist")
            return
        curr_user: User = curr_user_snap.to_dict()
        curr_user_name: str = curr_user["name"]
        
        # Get current company information
        curr_company_id: str = curr_user["company"]
        curr_company_ref: fs.DocumentReference = c_ref.document(curr_company_id)
        curr_company_snap: fs.DocumentSnapshot = curr_company_ref.get()
        if not curr_company_snap.exists:
            print(f"Error: Company {curr_company_id} does not exist")
            return
        curr_company: Company = curr_company_snap.to_dict()
        curr_company_name: str = curr_company["name"]

        # TODO: get some kind of selection UI
        companies_to_select: List[Company] = query_for_company_name(query_term)
        # TODO: some kind of means to select from the companies
        # selected_company_id: str = "12345"
        # # Update in firestore
        # curr_user_ref.update({
        #     "company": selected_company_id,
        # })
    else:
        load_dotenv(dotenv_path)
        curr_user_id: Optional[str] = os.getenv("CURRENT_USER")
        if curr_user_id:
            curr_user_ref: fs.DocumentReference = u_ref.document(curr_user_id)
            curr_user_snap: fs.DocumentSnapshot = curr_user_ref.get()
            if not curr_user_snap.exists:
                curr_user_name: str = "User not set"
                curr_user_company: str = "No company"
            else:
                curr_user: User = curr_user_snap.to_dict()
                curr_user_name: str = curr_user["name"]
                curr_user_company: str = curr_user["company"]
        else:
            curr_user_name: str = "User not set"
            curr_user_company: str = "No company"
        
        print(f"Current user: {curr_user_name} (company: {curr_user_company})")

        users_to_select: List[User] = query_for_user_name(query_term)
        # TODO: some kind of means to select from the users
        selected_user_id: str = "12345"
        # update the .env file to store the user information
        set_key(dotenv_path, "CURRENT_USER", selected_user_id)

if __name__ == "__main__":
    main("Hello there")
