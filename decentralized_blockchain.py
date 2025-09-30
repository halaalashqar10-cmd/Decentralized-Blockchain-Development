import hashlib
import json
import time
from urllib.parse import urlparse
from flask import Flask, request
import requests

class LedgerBlock:
    def __init__(self, block_id, records, prev_hash, created_at=None, nonce_value=0):
        self.block_id = block_id
        self.records = records
        self.prev_hash = prev_hash
        self.created_at = created_at or time.time()
        self.nonce_value = nonce_value
        self.block_hash = self.generate_hash()

    def generate_hash(self):
        block_info = {
            "block_id": self.block_id,
            "records": self.records,
            "prev_hash": self.prev_hash,
            "created_at": self.created_at,
            "nonce_value": self.nonce_value
        }
        block_str = json.dumps(block_info, sort_keys=True)
        return hashlib.sha256(block_str.encode()).hexdigest()

class DecentralizedLedger:
    def __init__(self, difficulty_level=2):
        self.pending_records = []
        self.ledger_chain = []
        self.network_nodes = set()
        self.difficulty_level = difficulty_level
        self.create_origin_block()

    def create_origin_block(self):
        origin = LedgerBlock(0, ["Origin Block"], "0")
        origin.block_hash = self.proof_of_work(origin)
        self.ledger_chain.append(origin)

    @property
    def last_entry(self):
        return self.ledger_chain[-1]

    def proof_of_work(self, block):
        block.nonce_value = 0
        calc_hash = block.generate_hash()
        while not calc_hash.startswith('0' * self.difficulty_level):
            block.nonce_value += 1
            calc_hash = block.generate_hash()
        return calc_hash

    def add_record(self, record):
        self.pending_records.append(record)

    def append_block(self, block, proof):
        prev_hash = self.last_entry.block_hash
        if prev_hash != block.prev_hash:
            return False
        if not self.validate_proof(block, proof):
            return False
        block.block_hash = proof
        self.ledger_chain.append(block)
        return True

    def validate_proof(self, block, block_hash):
        return block_hash.startswith('0' * self.difficulty_level) and block_hash == block.generate_hash()

    def mine_block(self):
        if not self.pending_records:
            return False
        new_block = LedgerBlock(
            block_id=self.last_entry.block_id + 1,
            records=self.pending_records,
            prev_hash=self.last_entry.block_hash
        )
        proof = self.proof_of_work(new_block)
        self.append_block(new_block, proof)
        self.pending_records = []
        return new_block.block_id

    def register_peer(self, address):
        parsed_url = urlparse(address)
        self.network_nodes.add(parsed_url.netloc)

    def consensus_algorithm(self):
        longest_chain = None
        max_length = len(self.ledger_chain)
        for node in self.network_nodes:
            try:
                res = requests.get(f'http://{node}/chain')
                if res.status_code == 200:
                    length = res.json()['length']
                    chain = res.json()['chain']
                    if length > max_length and self.check_chain_validity(chain):
                        max_length = length
                        longest_chain = chain
            except:
                continue
        if longest_chain:
            self.ledger_chain = [self.dict_to_block(b) for b in longest_chain]
            return True
        return False

    def check_chain_validity(self, chain):
        for i in range(1, len(chain)):
            curr = chain[i]
            prev = chain[i-1]
            if curr['prev_hash'] != prev['block_hash']:
                return False
            recompute_hash = hashlib.sha256(json.dumps({
                "block_id": curr['block_id'],
                "records": curr['records'],
                "prev_hash": curr['prev_hash'],
                "created_at": curr['created_at'],
                "nonce_value": curr['nonce_value']
            }, sort_keys=True).encode()).hexdigest()
            if curr['block_hash'] != recompute_hash:
                return False
        return True

    def dict_to_block(self, block_dict):
        blk = LedgerBlock(block_dict['block_id'],
                          block_dict['records'],
                          block_dict['prev_hash'],
                          block_dict['created_at'],
                          block_dict['nonce_value'])
        blk.block_hash = block_dict['block_hash']
        return blk


app = Flask(__name__)
ledger = DecentralizedLedger()

@app.route('/new_record', methods=['POST'])
def new_record():
    data = request.get_json()
    record = data.get("record")
    ledger.add_record(record)
    return "Record added", 201

@app.route('/mine', methods=['GET'])
def mine():
    blk_id = ledger.mine_block()
    if blk_id:
        return f"Block {blk_id} mined successfully", 200
    return "No records to mine", 400

@app.route('/chain', methods=['GET'])
def get_chain():
    chain_data = []
    for blk in ledger.ledger_chain:
        chain_data.append({
            "block_id": blk.block_id,
            "records": blk.records,
            "prev_hash": blk.prev_hash,
            "created_at": blk.created_at,
            "nonce_value": blk.nonce_value,
            "block_hash": blk.block_hash
        })
    return json.dumps({"length": len(chain_data),
                       "chain": chain_data})

@app.route('/register_peer', methods=['POST'])
def register_peer():
    node_address = request.get_json().get("address")
    if not node_address:
        return "Invalid data", 400
    ledger.register_peer(node_address)
    return "Peer node added", 201

@app.route('/consensus', methods=['GET'])
def consensus():
    replaced = ledger.consensus_algorithm()
    if replaced:
        return "Chain replaced with longer one", 200
    return "This chain is authoritative", 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)
