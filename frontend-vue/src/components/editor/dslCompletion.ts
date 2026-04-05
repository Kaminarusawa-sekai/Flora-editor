/**
 * DSL 智能补全模块
 * 提供上下文感知的代码补全功能
 */
import * as monaco from 'monaco-editor';

// DSL 关键字
const DSL_KEYWORDS = ['Class', 'ID', 'Capability', 'DataScope', 'SubAgents'];

// 常用数据类型
const DATA_TYPES = [
  { label: 'String', detail: '字符串类型' },
  { label: 'Integer', detail: '整数类型' },
  { label: 'Float', detail: '浮点数类型' },
  { label: 'Boolean', detail: '布尔类型' },
  { label: 'List', detail: '列表类型' },
  { label: 'Set', detail: '集合类型' },
  { label: 'Map', detail: '映射类型' },
  { label: 'Enum', detail: '枚举类型' },
  { label: 'Date', detail: '日期类型' },
  { label: 'DateTime', detail: '日期时间类型' },
  { label: 'JSON', detail: 'JSON 对象类型' },
  { label: 'Any', detail: '任意类型' },
];

// 关系类型
const RELATION_TYPES = [
  { label: 'compose', detail: '组合关系 - 子智能体是父智能体的一部分' },
  { label: 'depend', detail: '依赖关系 - 需要另一个智能体的输出' },
];

/**
 * 获取当前行的上下文
 */
function getLineContext(model: monaco.editor.ITextModel, position: monaco.Position): {
  lineContent: string;
  textBeforeCursor: string;
  currentWord: string;
  isAfterKeyword: string | null;
  isInDataScope: boolean;
  isInSubAgents: boolean;
} {
  const lineContent = model.getLineContent(position.lineNumber);
  const textBeforeCursor = lineContent.substring(0, position.column - 1);

  // 获取当前单词
  const wordInfo = model.getWordUntilPosition(position);
  const currentWord = wordInfo.word;

  // 检查是否在关键字后面
  let isAfterKeyword: string | null = null;
  for (const keyword of DSL_KEYWORDS) {
    if (textBeforeCursor.trim().startsWith(keyword + ':')) {
      isAfterKeyword = keyword;
      break;
    }
  }

  // 检查是否在 DataScope 或 SubAgents 块内
  let isInDataScope = false;
  let isInSubAgents = false;

  // 向上查找最近的关键字
  for (let i = position.lineNumber - 1; i >= 1; i--) {
    const line = model.getLineContent(i).trim();
    if (line.startsWith('DataScope:')) {
      isInDataScope = true;
      break;
    }
    if (line.startsWith('SubAgents:')) {
      isInSubAgents = true;
      break;
    }
    // 遇到其他关键字则停止
    if (DSL_KEYWORDS.some(k => line.startsWith(k + ':'))) {
      break;
    }
  }

  // 当前行也可能是关键字行
  if (lineContent.trim().startsWith('DataScope:')) {
    isInDataScope = false; // 关键字行本身不算在块内
  }
  if (lineContent.trim().startsWith('SubAgents:')) {
    isInSubAgents = false;
  }

  return {
    lineContent,
    textBeforeCursor,
    currentWord,
    isAfterKeyword,
    isInDataScope,
    isInSubAgents,
  };
}

/**
 * 从代码中提取已定义的智能体 ID
 */
function extractAgentIds(model: monaco.editor.ITextModel): string[] {
  const agentIds: string[] = [];
  const lineCount = model.getLineCount();

  for (let i = 1; i <= lineCount; i++) {
    const line = model.getLineContent(i).trim();
    if (line.startsWith('ID:')) {
      const id = line.substring(3).trim();
      if (id) {
        agentIds.push(id);
      }
    }
  }

  return agentIds;
}

/**
 * 创建补全提供者
 */
export function createCompletionProvider(
  getExternalAgentIds?: () => string[]
): monaco.languages.CompletionItemProvider {
  return {
    triggerCharacters: [':', '-', '#', ' ', '['],

    provideCompletionItems(
      model: monaco.editor.ITextModel,
      position: monaco.Position
    ): monaco.languages.ProviderResult<monaco.languages.CompletionList> {
      const context = getLineContext(model, position);
      const suggestions: monaco.languages.CompletionItem[] = [];
      const range = {
        startLineNumber: position.lineNumber,
        startColumn: position.column - context.currentWord.length,
        endLineNumber: position.lineNumber,
        endColumn: position.column,
      };

      // 1. 行首：提示关键字
      const trimmedBefore = context.textBeforeCursor.trim();
      const isAtLineStart = trimmedBefore === '' || trimmedBefore === context.currentWord;

      if (isAtLineStart) {
        for (const keyword of DSL_KEYWORDS) {
          if (context.currentWord === '' || keyword.toLowerCase().startsWith(context.currentWord.toLowerCase())) {
            suggestions.push({
              label: keyword + ':',
              kind: monaco.languages.CompletionItemKind.Keyword,
              insertText: keyword + ':',
              detail: getKeywordDetail(keyword),
              range,
              sortText: '0' + keyword, // 关键字优先
            });
          }
        }
      }

      // 2. DataScope 块内：提示 "- 字段名 # 类型: 类型"
      if (context.isInDataScope) {
        // 如果是 "-" 开头，提示字段模板
        if (context.textBeforeCursor.trim() === '-' || context.textBeforeCursor.trim() === '') {
          suggestions.push({
            label: '- field # 类型: Type',
            kind: monaco.languages.CompletionItemKind.Snippet,
            insertText: '- ${1:fieldName} # 类型: ${2:String}',
            insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
            detail: '数据字段模板',
            documentation: '格式: - 字段名 # 类型: 类型名',
            range,
          });
        }

        // 如果在 "# 类型:" 后面，提示类型
        if (context.textBeforeCursor.includes('# 类型:') || context.textBeforeCursor.includes('#类型:')) {
          for (const type of DATA_TYPES) {
            if (type.label.toLowerCase().startsWith(context.currentWord.toLowerCase())) {
              suggestions.push({
                label: type.label,
                kind: monaco.languages.CompletionItemKind.TypeParameter,
                insertText: type.label,
                detail: type.detail,
                range,
              });
            }
          }
        }
      }

      // 3. SubAgents 块内：提示 AgentRef 和已定义的智能体
      if (context.isInSubAgents) {
        // 提示 AgentRef 模板
        if (context.textBeforeCursor.trim() === '-' || context.textBeforeCursor.trim() === '') {
          suggestions.push({
            label: '- AgentRef: id [seq: n]',
            kind: monaco.languages.CompletionItemKind.Snippet,
            insertText: '- AgentRef: ${1:agent_id} [seq: ${2:1}]',
            insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
            detail: '子智能体引用模板',
            documentation: '格式: - AgentRef: 智能体ID [seq: 序号]',
            range,
          });

          suggestions.push({
            label: '- AgentRef: id [seq: n, depends: ids]',
            kind: monaco.languages.CompletionItemKind.Snippet,
            insertText: '- AgentRef: ${1:agent_id} [seq: ${2:1}, depends: ${3:other_id}]',
            insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
            detail: '带依赖的子智能体引用',
            documentation: '格式: - AgentRef: 智能体ID [seq: 序号, depends: 依赖ID]',
            range,
          });
        }

        // 如果在 "AgentRef:" 后面，提示已定义的智能体 ID
        if (context.textBeforeCursor.includes('AgentRef:')) {
          const localAgentIds = extractAgentIds(model);
          const externalAgentIds = getExternalAgentIds?.() || [];
          const allAgentIds = [...new Set([...localAgentIds, ...externalAgentIds])];

          for (const agentId of allAgentIds) {
            if (agentId.toLowerCase().startsWith(context.currentWord.toLowerCase())) {
              suggestions.push({
                label: agentId,
                kind: monaco.languages.CompletionItemKind.Reference,
                insertText: agentId,
                detail: '智能体引用',
                range,
              });
            }
          }
        }

        // 如果在 "depends:" 后面，提示已定义的智能体 ID
        if (context.textBeforeCursor.includes('depends:')) {
          const localAgentIds = extractAgentIds(model);
          const externalAgentIds = getExternalAgentIds?.() || [];
          const allAgentIds = [...new Set([...localAgentIds, ...externalAgentIds])];

          for (const agentId of allAgentIds) {
            if (agentId.toLowerCase().startsWith(context.currentWord.toLowerCase())) {
              suggestions.push({
                label: agentId,
                kind: monaco.languages.CompletionItemKind.Reference,
                insertText: agentId,
                detail: '依赖的智能体',
                range,
              });
            }
          }
        }
      }

      // 4. Class: 后面提示智能体类型
      if (context.isAfterKeyword === 'Class') {
        suggestions.push({
          label: 'Agent',
          kind: monaco.languages.CompletionItemKind.Class,
          insertText: 'Agent',
          detail: '智能体类',
          range,
        });
      }

      // 5. 提供完整的智能体模板
      if (context.textBeforeCursor.trim() === '' && context.currentWord === '') {
        suggestions.push({
          label: 'Agent Template',
          kind: monaco.languages.CompletionItemKind.Snippet,
          insertText: [
            'Class: Agent',
            'ID: ${1:my_agent}',
            'Capability:',
            '> ${2:描述智能体的能力}',
            'DataScope:',
            '- ${3:field1} # 类型: ${4:String}',
            'SubAgents:',
            '- AgentRef: ${5:sub_agent} [seq: ${6:1}]',
            '',
          ].join('\n'),
          insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
          detail: '完整智能体模板',
          documentation: '创建一个完整的智能体定义',
          range,
          sortText: '1template', // 模板次优先
        });

        suggestions.push({
          label: 'Simple Agent',
          kind: monaco.languages.CompletionItemKind.Snippet,
          insertText: [
            'Class: Agent',
            'ID: ${1:my_agent}',
            'Capability:',
            '> ${2:描述智能体的能力}',
            'DataScope:',
            'SubAgents:',
            '',
          ].join('\n'),
          insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
          detail: '简单智能体模板',
          documentation: '创建一个简单的智能体定义（无数据和子智能体）',
          range,
          sortText: '1simple',
        });
      }

      return { suggestions };
    },
  };
}

/**
 * 获取关键字的详细说明
 */
function getKeywordDetail(keyword: string): string {
  switch (keyword) {
    case 'Class':
      return '定义智能体类型（通常为 Agent）';
    case 'ID':
      return '智能体的唯一标识符';
    case 'Capability':
      return '智能体的能力描述（以 > 开头）';
    case 'DataScope':
      return '智能体的数据作用域（字段列表）';
    case 'SubAgents':
      return '子智能体列表（组合关系）';
    default:
      return '';
  }
}

/**
 * 注册 DSL 补全提供者
 */
export function registerDSLCompletion(
  getExternalAgentIds?: () => string[]
): monaco.IDisposable {
  return monaco.languages.registerCompletionItemProvider(
    'agent-dsl',
    createCompletionProvider(getExternalAgentIds)
  );
}
