"""
Agent Zul: tool dan skill dibagi menjadi enam agent untuk editor lewat ACP.

Gunanya:
    Satu agent dengan semua tool Zul dan skill pool terlalu besar untuk
    model, terutama model lokal. Paket ini membaginya menjadi enam agent
    kecil, dan setiap agent hanya melihat tool untuk pekerjaannya. Isinya:

    catalog     enam agent: nama, instruksi, dan tool-nya     tanpa extra
    tools       memuat dan menjalankan tool sebuah agent      tanpa extra
    runner      engine API: model memanggil tool agent        tanpa extra

    Model API dihubungkan lewat extra llm, editor lewat extra acp, dan
    code assistant mendapat tool agent lewat MCP server (extra mcp).

Cara pakai:
    zul acp list                          # enam agent dan tool-nya
    zul acp check dokumen                 # apakah semua tool bisa dimuat
    zul acp serve dokumen                 # agent ACP dengan model API
    zul acp serve kode -- gemini --acp    # lewat code assistant ACP
"""
