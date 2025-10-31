// 测试示例：计算器应用
const { test, utils } = require('./test-framework.js');

// 简单的计算器类
class Calculator {
    add(a, b) {
        return a + b;
    }

    subtract(a, b) {
        return a - b;
    }

    multiply(a, b) {
        return a * b;
    }

    divide(a, b) {
        if (b === 0) {
            throw new Error('除数不能为零');
        }
        return a / b;
    }

    async asyncCalculate(a, b, operation) {
        await utils.delay(50); // 模拟异步操作

        switch (operation) {
            case 'add':
                return this.add(a, b);
            case 'subtract':
                return this.subtract(a, b);
            case 'multiply':
                return this.multiply(a, b);
            case 'divide':
                return this.divide(a, b);
            default:
                throw new Error('未知操作');
        }
    }
}

// 创建计算器实例
const calc = new Calculator();

// 数学运算测试
test.test('加法测试 - 正数', () => {
    test.assert.equal(calc.add(2, 3), 5, '2 + 3 应该等于 5');
});

test.test('加法测试 - 负数', () => {
    test.assert.equal(calc.add(-2, -3), -5, '-2 + (-3) 应该等于 -5');
});

test.test('减法测试', () => {
    test.assert.equal(calc.subtract(10, 4), 6, '10 - 4 应该等于 6');
});

test.test('乘法测试', () => {
    test.assert.equal(calc.multiply(3, 7), 21, '3 × 7 应该等于 21');
});

test.test('除法测试 - 正常情况', () => {
    test.assert.equal(calc.divide(15, 3), 5, '15 ÷ 3 应该等于 5');
});

test.test('除法测试 - 除零错误', () => {
    test.assert.throws(() => {
        calc.divide(5, 0);
    }, '除零操作应该抛出错误');
});

// 异步计算测试
test.test('异步加法测试', async () => {
    const result = await calc.asyncCalculate(5, 10, 'add');
    test.assert.equal(result, 15, '异步加法应该返回正确结果');
});

test.test('异步除法测试', async () => {
    const result = await calc.asyncCalculate(20, 4, 'divide');
    test.assert.equal(result, 5, '异步除法应该返回正确结果');
});

test.test('异步操作错误处理', async () => {
    try {
        await calc.asyncCalculate(1, 2, 'unknown');
        test.assert.truthy(false, '应该抛出错误');
    } catch (error) {
        test.assert.truthy(error.message.includes('未知操作'), '错误消息应该正确');
    }
});

// 数据验证测试
test.test('输入验证 - 数字类型', () => {
    test.assert.equal(calc.add(Number('2'), 3), 5, '字符串数字应该能正确计算');
});

test.test('边界值测试 - 大数计算', () => {
    const result = calc.add(Number.MAX_SAFE_INTEGER, 1);
    test.assert.truthy(result > Number.MAX_SAFE_INTEGER, '应该能处理大数计算');
});

// 性能测试
test.test('性能测试 - 批量计算', async () => {
    const startTime = Date.now();

    for (let i = 0; i < 1000; i++) {
        calc.add(i, i + 1);
    }

    const endTime = Date.now();
    const duration = endTime - startTime;

    test.assert.truthy(duration < 100, `批量计算应该在100ms内完成，实际耗时: ${duration}ms`);
});

// 集成测试
test.test('集成测试 - 复杂计算流程', async () => {
    // 模拟一个复杂的计算流程：(a + b) * c / d
    const a = 10, b = 5, c = 3, d = 5;

    const sum = await calc.asyncCalculate(a, b, 'add');
    const product = calc.multiply(sum, c);
    const result = calc.divide(product, d);

    test.assert.equal(result, 9, '(10 + 5) × 3 ÷ 5 应该等于 9');
});

// 运行所有测试
test.run().catch(console.error);